"""Draw and stage an offline two-reader human feasibility pilot from archived labels."""
import argparse
import csv
import hashlib
from html import escape
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import urlsplit

import pandas as pd

from history import ROOT, SRC, RQ, RAW, KEY, parts, boolcol, normalize, timestamp

SEED = "rcrc-human-feasibility-48-v1"
DAYS = (7, 30)
CONVERSATION = {"issue_comment", "review_comment", "pull_request_review"}
PHYSICAL_PR = ["repo", "pr_number"]
OUTCOMES = ["acknowledgment", "attempt", "request_revision", "technical_resolution",
            "requester_followup", "explicit_verification", "explicit_unresolved"]
FIELDS = ["case", "cutoff_days", "usable_target", "competing_targets", "competing_request_ids",
          "attribution", "attribution_action_ids", "timing_provenance"]
for outcome in OUTCOMES:
    FIELDS.extend([outcome, outcome + "_evidence"])
FIELDS += ["insufficiency_reason", "seconds"]


def h(value):
    return hashlib.sha256(value.encode()).hexdigest()


def priority(items, salt):
    return items.map(lambda value: h(f"{SEED}|{salt}|{value}"))


def draw(private):
    frame = pd.read_parquet(private / "request-frame.parquet")
    valid = (frame.artifact_type.eq("pull_request") & frame.pr_number.notna() & frame.opener.eq(frame.focal)
             & frame.request_author.fillna("").ne("") & ~frame.request_is_focal.fillna(True)
             & frame.is_bot_request.eq(False) & frame.source_type.isin(CONVERSATION))
    frame = frame[valid.fillna(False)].copy()
    cols = ["anchor_id", "same_target_assessable", "uptake__bounded", "uptake__30"]
    outcome = parts(RQ / "outcomes")[cols]
    for name in cols[1:]:
        outcome[name] = boolcol(outcome[name])
    frame = frame.merge(outcome, on="anchor_id", validate="one_to_one")
    frame["adjudicated"] = frame.anchor_id.isin(parts(RQ / "adjudicated_annotations").anchor_id)
    frame["group"] = "no_detected_30d"
    frame.loc[frame.uptake__30, "group"] = "first_detected_after_episode"
    frame.loc[frame.uptake__30 & frame.uptake__bounded, "group"] = "detected_in_episode"
    frame["multiple_messages"] = frame.groupby(PHYSICAL_PR).request_message_id.transform("nunique") > 1
    frame["pr_observations"] = frame.groupby(PHYSICAL_PR).anchor_id.transform("size")
    # Fix one target per physical PR before outcome-based sampling to prevent cross-case previews.
    reps = frame.assign(rank=priority(frame.anchor_id, "representative")).sort_values("rank").drop_duplicates(PHYSICAL_PR)
    strata = ["group", "multiple_messages", "adjudicated"]
    selected = []
    for cell, records in reps.groupby(strata, sort=True):
        records = records.assign(rank=priority(records.anchor_id, "within-cell")).sort_values("rank")
        if len(records) < 4:
            raise ValueError("A required timing, multiplicity and adjudication cell is underfilled")
        # Include difficult, originally unassessable cases in the no-detected cell when available.
        uncertain = ~records.same_target_assessable
        split_uncertain = cell[0] == "no_detected_30d" and uncertain.any() and (~uncertain).sum() >= 3
        if split_uncertain:
            allocations = [(records[uncertain], 1), (records[~uncertain], 3)]
        else:
            allocations = [(records, 4)]
        for candidates, n in allocations:
            sample = candidates.head(n).copy()
            sample["conditional_probability"] = n / len(candidates)
            selected.append(sample)
    result = pd.concat(selected).assign(order=lambda d: priority(d.anchor_id, "reader-id")).sort_values("order")
    result["case"] = [f"C{i:02d}" for i in range(1, len(result)+1)]
    assert len(result) == 48 and not result.duplicated(PHYSICAL_PR).any()
    assert result.groupby("group").size().eq(16).all()
    return result, frame, reps


def link_key(url):
    parsed = urlsplit(url)
    if parsed.hostname not in {"github.com", "www.github.com"}:
        return None
    # The fragment is author-independent and globally identifies this event kind within GitHub.
    match = re.fullmatch(r"(discussion_r|r|issuecomment-|pullrequestreview-)(\d+)", parsed.fragment)
    repo = "/".join(parsed.path.lower().strip("/").split("/")[:2])
    if match:
        kind = "inline" if match[1] in {"r", "discussion_r"} else match[1]
        return repo, kind, match[2]
    commit = re.search(r"/commits?/([0-9a-f]{40})/?$", parsed.path, re.I)
    return (repo, "commit", commit[1].lower()) if commit else None


def redacted(text, aliases, links):
    value = "" if pd.isna(text) else str(text)
    def replace_link(match):
        url = match[0].rstrip(".,);]'\":")
        try:
            local = links.get(link_key(url))
        except ValueError:
            local = None
        return "[link to "+local+"]" if local else "[link]"
    value = re.sub(r"https?://[^\s<>]+|www\.[^\s<>]+", replace_link, value, flags=re.I)
    value = re.sub(r"[\w.+-]+@[\w.-]+\.[a-z]{2,}", "[email]", value, flags=re.I)
    for name, replacement in aliases:
        value = re.sub(r"(?<![\w-])@?" + re.escape(name) + r"(?![\w-])", lambda _:replacement, value, flags=re.I)
    value = re.sub(r"(?<![\w.])@[\w-]+(?:/[\w.-]+)?", "[account]", value)
    value = re.sub(r"\b[a-f0-9]{7,64}\b", "[hash]", value, flags=re.I)
    return value


def packet(records, target, day):
    index = target.request_timestamp
    rows = records[records.ts.between(index-pd.Timedelta(days=7), index+pd.Timedelta(days=day))].copy()
    rows = rows.sort_values(["ts", "source_type", "message_id"], kind="stable")
    assert len(rows) and rows.ts.max() <= index+pd.Timedelta(days=day)
    role = {target.focal:"contributor", target.request_author:"requester"}
    others = [a for a in rows.actor.unique() if a and a not in role]
    role.update({a:f"other-{i+1:02d}" for i,a in enumerate(others)})
    accounts = {a:"["+r+"]" for a,r in role.items()}
    accounts.update({x:"[organization or project]" for x in (target.organization, target.repo, *target.repo.split("/"))
                     if isinstance(x, str) and x and x not in accounts})
    for name in rows.student_name.dropna().astype(str).unique():
        if name.strip():
            accounts[name] = "[name]"
    aliases = sorted(accounts.items(), key=lambda pair:-len(pair[0]))
    links = {}
    for index_number, url in enumerate(rows.artifact_url, 1):
        if pd.notna(url):
            key = link_key(str(url))
            if key:
                if key in links:
                    links[key] = None
                else:
                    links[key] = f"E{index_number:04d}"
    items = []
    for i, row in enumerate(rows.itertuples(), 1):
        offset = int((row.ts-index).total_seconds())
        is_target = str(row.message_id)==str(target.request_message_id)
        if is_target:
            assert row.ts == index and row.actor == target.request_author
        if offset < 0:
            relation = "earlier context"
        elif offset == 0:
            relation = "nominated target" if is_target else "same recorded time, unordered"
        else:
            relation = "later evidence candidate"
        item = dict(id=f"E{i:04d}", seconds=offset, role=role.get(row.actor, "unknown actor"),
                    channel=row.source_type, relation=relation, body=redacted(row.body, aliases, links))
        items.append(item)
    assert sum(r["relation"]=="nominated target" for r in items)==1
    return items


def html_packet(case, day, items):
    pieces = ['<!doctype html><meta charset="utf-8"><title>Offline review packet</title>',
              '<style>body{font:16px system-ui;max-width:82ch;margin:2em auto}pre{white-space:pre-wrap;overflow-wrap:anywhere}article{border-top:1px solid #aaa}mark{padding:2px}</style>',
              f"<h1>{case} · day {day}</h1>",
              "<p>Seven days of earlier context and all retained later messages through this cutoff. "
              "Offsets are seconds relative to the nominated target. Stored text is an editable snapshot. "
              "No verified historical file diff is supplied. Read the target first. Cite evidence record IDs.</p>"]
    for item in items:
        title = f'{item["id"]} · {item["seconds"]:+d} s · {item["role"]} · {item["channel"]} · {item["relation"]}'
        label = escape(title)
        if item["relation"] == "nominated target":
            label = "<mark>"+label+"</mark>"
        pieces += ["<article><h2>"+label+"</h2><pre>"+escape(item["body"])+"</pre></article>"]
    return "\n".join(pieces) + "\n"


def prepare(private):
    private = private.resolve()
    if private.is_relative_to(ROOT.parent) or private.is_relative_to(SRC) or private.stat().st_mode & 0o077:
        raise ValueError("Use private storage outside the release")
    if (private / "pilot-48").exists():
        raise FileExistsError("Preserve the frozen pilot. Use a fresh private directory to regenerate.")
    os.umask(0o077)
    sample, frame, reps = draw(private)
    cols = KEY + ["timestamp","author_id","message_id","source_type","body","student_name","artifact_url"]
    raw = pd.read_parquet(RAW / "source_v320_interaction_messages.parquet", columns=cols,
                          filters=[("project_key","in",sample.project_key.unique().tolist())])
    raw = raw.merge(sample[KEY].drop_duplicates(), on=KEY, validate="many_to_one")
    raw["ts"] = timestamp(raw.timestamp)
    raw["actor"] = normalize(raw.author_id).fillna("")
    threads = dict(tuple(raw.groupby(KEY)))
    stats = []
    with tempfile.TemporaryDirectory(dir=private) as tmp:
        out = Path(tmp) / "pilot-48"
        out.mkdir()
        key_cols = ["case", "anchor_id", "project_key", "repo", "pr_number", "request_message_id", "group",
                    "multiple_messages", "adjudicated", "same_target_assessable", "conditional_probability","pr_observations"]
        sample[key_cols].to_csv(out / "custodian-key.csv",index=False)
        urls = []
        for day in DAYS:
            directory = out / f"day-{day}"
            directory.mkdir()
            for target in sample.itertuples():
                thread = threads[tuple(getattr(target,k) for k in KEY)]
                items = packet(thread, target, day)
                body = html_packet(target.case, day, items)
                path = directory / f"{target.case}.html"
                path.write_text(body)
                urls.append({"case":target.case, "cutoff":day, "sha256":h(body),
                             "target_id":next(i["id"] for i in items if i["relation"]=="nominated target"),
                             "all_ids":[i["id"] for i in items],
                             "later_ids":[i["id"] for i in items if i["seconds"]>0]})
                stats.append(dict(cutoff=day, evidence_records=len(items), later_records=sum(i["seconds"]>0 for i in items)))
            for rater in ("A","B"):
                ordered = sample.assign(rank=priority(sample.anchor_id,f"{rater}-{day}")).sort_values("rank")
                with (directory / f"reader-{rater}.csv").open("x", newline="") as stream:
                    writer = csv.DictWriter(stream,fieldnames=FIELDS)
                    writer.writeheader()
                    writer.writerows(dict(case=c,cutoff_days=day) for c in ordered.case)
        (out / "custodian-manifest.json").write_text(json.dumps(urls,indent=2))
        out.rename(private / "pilot-48")
    pub = ROOT/"tables"
    cells = ["group","multiple_messages","adjudicated"]
    flow = pd.concat([d.groupby(cells).size().rename(name) for d,name in
                      [(frame,"eligible_action_anchors"),(reps,"one_per_PR"),(sample,"sampled")]],axis=1)
    flow.to_csv(pub / "pilot-selection.csv")
    pd.DataFrame(stats).groupby("cutoff").agg(cases=("later_records","size"),
           median_total_records=("evidence_records","median"),max_total_records=("evidence_records","max"),
           no_later_record=("later_records",lambda s:int(s.eq(0).sum()))).to_csv(pub / "pilot-reading-load.csv")
    views = {(r["case"],r["cutoff"]):r for r in urls}
    changed = sum(len(views[(c,30)]["later_ids"])>len(views[(c,7)]["later_ids"]) for c in sample.case)
    summary = dict(eligible_anchors=len(frame), eligible_physical_PRs=len(reps), selected_requests=len(sample),
                   PRs=len(sample.drop_duplicates(PHYSICAL_PR)), projects=sample.project_key.nunique(),
                   organizations=sample.organization.nunique(), unassessable_original=int((~sample.same_target_assessable).sum()),
                   multi_request_PRs=int(sample.multiple_messages.sum()), adjudicated_original=int(sample.adjudicated.sum()),
                   gains_later_record_day7_to_day30=changed, independently_rated=0, seed=SEED)
    (pub/"pilot-draw.json").write_text(json.dumps(summary, indent=2)+"\n")
    for path in pub.glob("pilot-*"):
        path.chmod(0o644)
    print(json.dumps(summary))


if __name__=="__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("private", type=Path)
    prepare(ap.parse_args().private)
