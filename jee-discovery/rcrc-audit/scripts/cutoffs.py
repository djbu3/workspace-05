"""Prefix-only evidence for historical request anchors. The cutoff pass never sees full-window ratings."""
import argparse
from bisect import bisect_right
from collections import defaultdict
import hashlib
from pathlib import Path
import os

import numpy as np
import pandas as pd
from signals import CONVERSATION, URL, cues, locator, norm, parts, usable_quote

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parent.parent
SOURCE = ROOT / "workspace-02/data/census"
DEFAULT_PRIVATE = ROOT / "jee-rcrc-private"
KEY = ["project_key", "repository", "thread_id"]
DAYS = [1, 3, 7, 14, 30]
DAY = pd.Timedelta(days=1)
BAD = {"", "nan", "none", "<na>", "ghost", "[deleted]", "deleted", "unknown"}
GENERAL = ["focal_conversation", "focal_commit_same_pr", "requester_any_followup"]
TARGET = ["any_attributed_action","focal_linked_response","acknowledgment","attempt_statement","revision_claim",
          "linked_commit","requester_linked_followup","explicit_check_report","positive_check_report","explicit_unresolved",
          "any_account_check_report","any_account_positive_check","any_account_check_with_result","any_account_unresolved"]
MEASURES = GENERAL + TARGET
HORIZONS = ["episode_witness", "1d", "3d", "7d", "14d", "30d"]

def eligible(frame):
    usable = (frame.artifact_type.eq("pull_request") & frame.source_type.isin(CONVERSATION)
              & ~frame.is_bot_request & frame.opener.eq(frame.focal)
              & frame.request_author.ne(frame.focal) & ~frame.request_author.fillna("").isin(BAD)
              & ~frame.focal.fillna("").isin(BAD))
    return usable.fillna(False)

def target_candidates(message, earlier, refs, quoted):
    """Match only already-recorded request messages. Never use later anchors to resolve an earlier action."""
    candidates=set()
    link_hits={r.anchor_id for r, key, _ in earlier if key is not None and key in refs}
    candidates.update(link_hits)
    for term in quoted:
        matches={r.anchor_id for r, _, body in earlier if term in body}
        candidates.update(matches)
    # Multiple explicit comment links (even outside this frame) can confound a whole-body claim.
    if len(candidates)!=1 or len(refs)>1 or (refs and not link_hits):
        return None, "ambiguous" if candidates else "none"
    if message.source_type not in CONVERSATION | {"commit_message"}:
        return None, "none"
    return next(iter(candidates)), "permalink" if link_hits else "quotation"

def consequences(m, target, own):
    actor=m.actor
    result=set()
    if m.source_type in CONVERSATION and actor==target.focal:
        result.add("focal_linked_response")
        flags=cues(own)
        result.update(k for k in ["acknowledgment","attempt_statement","revision_claim","explicit_unresolved"] if flags[k])
    if m.source_type=="commit_message" and actor==target.focal:
        result.add("linked_commit")
    if m.source_type in CONVERSATION and actor==target.request_author:
        result.add("requester_linked_followup")
        flags=cues(own)
        result.update(k for k in ["explicit_check_report","positive_check_report","explicit_unresolved"] if flags[k])
    if result:
        result.add("any_attributed_action")
    if m.source_type in CONVERSATION and not getattr(m,"bot_flag",False):
        flags=cues(own)
        for target_field,flag in [("any_account_check_report","explicit_check_report"),
                                  ("any_account_positive_check","positive_check_report"),
                                  ("any_account_check_with_result","check_and_result"),
                                  ("any_account_unresolved","explicit_unresolved")]:
            if flags[flag]:
                result.add(target_field)
    return result

def analyze_thread(anchors, events):
    ordered=list(anchors.sort_values(["request_timestamp","anchor_id"]).itertuples(index=False))
    take=[a for a in ordered if a.eligible]
    if not take:
        return []
    messages=list(events.sort_values(["timestamp","message_id"]).itertuples(index=False))
    by_id={m.message_id:m for m in messages}
    candidates=[]
    for a in ordered:
        m=by_id[a.request_message_id]
        own,_=parts(m.body)
        body=" "+norm(URL.sub(" ",own))+" "
        candidates.append((a,locator(m.artifact_url or ""),body))
    anchor_times=[a.request_timestamp for a in ordered]
    times=[m.timestamp for m in messages]
    first={a.anchor_id:{} for a in take}
    trusted={a.anchor_id:{} for a in take}
    multi_mentions={a.anchor_id:[] for a in take}
    # A substantive endpoint must itself identify the target; proximity and group size do not assign credit.
    for m in messages:
        if m.source_type not in CONVERSATION | {"commit_message"} or m.actor in BAD:
            continue
        prior=[c for c in candidates if c[0].request_timestamp<m.timestamp]
        if not prior:
            continue
        active=[c[0] for c in prior if c[0].eligible and m.timestamp<=c[0].request_timestamp+30*DAY]
        if not active:
            continue
        for a in active:
            hits=first[a.anchor_id]
            if m.actor==a.focal:
                if m.source_type in CONVERSATION:
                    hits.setdefault("focal_conversation",m.timestamp)
                elif m.source_type=="commit_message":
                    hits.setdefault("focal_commit_same_pr",m.timestamp)
            if m.actor==a.request_author and m.source_type in CONVERSATION:
                hits.setdefault("requester_any_followup",m.timestamp)
        own,quote_lines=parts(m.body)
        refs={key for url in URL.findall(own) if (key:=locator(url)) is not None}
        quoted=[(" "+term+" ") for line in quote_lines if (term:=usable_quote(URL.sub(" ",line)))]
        if not refs and not quoted:
            continue
        match,kind=target_candidates(m,prior,refs,quoted)
        if kind=="ambiguous":
            for a in active:
                multi_mentions[a.anchor_id].append(m.timestamp)
        for a in active:
            if a.anchor_id!=match:
                continue
            for metric in consequences(m,a,own):
                first[a.anchor_id].setdefault(metric,m.timestamp)
                if kind=="permalink":
                    trusted[a.anchor_id].setdefault(metric,m.timestamp)
    rows=[]
    for a in take:
        witness=max(a.request_timestamp,min(a.request_timestamp+30*DAY,a.episode_lower)) if pd.notna(a.episode_lower) else a.request_timestamp
        cutoffs=[witness]+[a.request_timestamp+n*DAY for n in DAYS]
        ties=events.loc[events.timestamp.eq(a.request_timestamp)&events.message_id.ne(a.request_message_id)]
        for name,end in zip(HORIZONS,cutoffs):
            row=dict(anchor_id=a.anchor_id,repo=a.repo,project_key=a.project_key,horizon=name,
                requests_by_index=bisect_right(anchor_times,a.request_timestamp),
                requests_by_cutoff=bisect_right(anchor_times,end),
                actions_at_same_timestamp=len(ties),any_record_at_or_beyond_cutoff=bool(times and times[-1]>=end),
                ambiguous_reference_in_risk_window=any(t<=end for t in multi_mentions[a.anchor_id]))
            for metric in MEASURES:
                t=first[a.anchor_id].get(metric)
                row[metric]=int(t is not None and t<=end)
                if name=="30d":
                    row[metric+"_first"]=t
                if metric in TARGET:
                    t=trusted[a.anchor_id].get(metric)
                    row["permalink_"+metric]=int(t is not None and t<=end)
            row["attempt_evidence"]=int(bool(row["attempt_statement"] or row["linked_commit"]))
            row["no_targeted_disposition_evidence"]=int(not any(row[k] for k in
                ["acknowledgment","attempt_evidence","revision_claim","any_account_check_report","any_account_unresolved"]))
            rows.append(row)
    return rows

def save_counts(data, keys, measures, path):
    out=data.groupby(keys,sort=False).agg(n=("anchor_id","size"),repositories=("repo","nunique")).join(
        data.groupby(keys,sort=False)[measures].sum()).reset_index()
    out.to_csv(BASE/"tables"/path,index=False)

def summarize(data):
    measures=MEASURES+["attempt_evidence","no_targeted_disposition_evidence","any_record_at_or_beyond_cutoff",
                        "ambiguous_reference_in_risk_window"]
    save_counts(data,["horizon"],measures,"prefix-outcomes.csv")
    save_counts(data,["horizon"],["permalink_"+s for s in TARGET],"prefix-permalink-only.csv")
    data["request_multiplicity"]=np.where(data.requests_by_cutoff>1,"multiple_by_cutoff","single_by_cutoff")
    save_counts(data,["horizon","request_multiplicity"],measures,"prefix-competing.csv")
    g=data[data.horizon=="30d"].groupby("repo")[measures].sum()
    rows=[]
    for metric in measures:
        rows.append(dict(measure=metric,repositories_with_positive=int((g[metric]>0).sum()),
                         largest_repository_positives=int(g[metric].max()),total=int(g[metric].sum())))
    pd.DataFrame(rows).to_csv(BASE/"tables/prefix-concentration.csv",index=False)
    # Bounds refer to episodes truncated at 30 days, conditional on stable archived text/creation times.
    lo=data[data.horizon=="episode_witness"].set_index("anchor_id")
    hi=data[data.horizon=="30d"].set_index("anchor_id").loc[lo.index]
    monotone=MEASURES+["attempt_evidence"]
    if not (lo[monotone]<=hi[monotone]).all().all():
        raise ValueError("Inconsistent episode evidence bounds")
    pd.DataFrame([dict(outcome=m,anchors=len(lo),witness_lower=int(lo[m].sum()),day30_upper=int(hi[m].sum()),
                       uncertain_between_bounds=int((hi[m]-lo[m]).sum())) for m in monotone]
                ).to_csv(BASE/"tables/prefix-episode-bounds.csv",index=False)

def run(private):
    if private.resolve().is_relative_to(BASE.parent):
        raise ValueError("Use private storage outside the release")
    frame=pd.read_parquet(private/"request-frame.parquet")
    frame["eligible"]=eligible(frame)
    assert frame.anchor_id.is_unique and len(frame)==6869
    frame["population"]="excluded"
    selectors=[
        (~frame.artifact_type.eq("pull_request"),"issue"),
        (~frame.source_type.isin(CONVERSATION),"other_anchor_channel"),
        (frame.is_bot_request,"automation_flag"),
        (frame.request_author.fillna("").isin(BAD)|frame.focal.fillna("").isin(BAD),"unknown_actor"),
        (frame.request_author.eq(frame.focal),"focal_requested"),
        (~frame.opener.eq(frame.focal).fillna(False),"opener_differs_or_unknown")]
    for mask,reason in selectors:
        frame.loc[mask & frame.population.eq("excluded"),"population"]=reason
    frame.loc[frame.eligible,"population"]="eligible"
    frame.groupby("population").size().rename("anchors").to_csv(BASE/"tables/prefix-population.csv")
    cols=KEY+["message_id","author_id","author_role","timestamp","body","source_type","artifact_url"]
    raw=pd.read_parquet(SOURCE/"source_v320_interaction_messages.parquet",columns=cols)
    selected=frame.loc[frame.eligible,KEY].drop_duplicates()
    raw=raw.merge(selected,on=KEY,validate="many_to_one")
    raw["actor"]=raw.author_id.astype("string").fillna("").str.strip().str.casefold()
    raw["bot_flag"]=raw.actor.str.endswith("[bot]") | raw.author_role.fillna("").str.lower().eq("bot")
    raw["timestamp"]=pd.to_datetime(raw.timestamp,utc=True)
    for col in ["body","artifact_url","message_id"]:
        raw[col]=raw[col].fillna("").astype(str)
    assert not raw.duplicated(KEY+["message_id"]).any()
    ix=raw.groupby(KEY).indices
    rows=[]
    for key,anchors in frame.groupby(KEY):
        if key in ix:
            rows.extend(analyze_thread(anchors,raw.iloc[ix[key]]))
    data=pd.DataFrame(rows)
    assert len(data)==int(frame.eligible.sum())*len(HORIZONS)
    assert not data.duplicated(["anchor_id","horizon"]).any()
    data.to_parquet(private/"cutoff-evidence.parquet",index=False)
    summarize(data)
    print(f"{int(frame.eligible.sum())} eligible request messages, {len(data)} cutoff records")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private",type=Path,default=DEFAULT_PRIVATE)
    args=parser.parse_args()
    os.umask(0o077)
    run(args.private)
