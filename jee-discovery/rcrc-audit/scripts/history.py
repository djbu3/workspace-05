"""Offline reconstruction of archived RCRC outcomes; export only grouped tables.

The private frame records the published anchors, independently recoverable source
keys and witnessed lower bounds on the unavailable original episode endpoints.
Run with the archive Python and pass --private to retain the private analysis keys.
"""
import argparse
import hashlib
import os
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT.parents[1] / "workspace-02"
RQ = SRC / "labels/rq3-request/v2.0.0"
EP = SRC / "labels/rcrc-episode/v2.0.0"
RAW = SRC / "data/census"
T = ROOT / "tables"
KEY = ["project_key", "repository", "thread_id"]
MKEY = KEY + ["message_id"]
BASE = ["uptake", "revision", "renewed_response", "human_verification", "approval",
        "evaluative_closure", "administrative_completion", "residual_work_transfer"]
COMPOSITES = ["full_cycle", "strict_verified_positive_closure"]
DAYS = [1, 3, 7, 14, 30]


def parts(directory):
    return pd.concat([pd.read_csv(p, dtype="string") for p in sorted(directory.glob("part-*.csv"))], ignore_index=True)


def boolcol(s):
    assert set(s.dropna().str.lower().unique()) <= {"true", "false"}
    return s.str.lower().eq("true").fillna(False).astype(bool)


def normalize(s):
    return s.astype("string").str.strip().str.lower()


def timestamp(s):
    return pd.to_datetime(s, utc=True, format="mixed")


def publish(name, data):
    df = data if isinstance(data, pd.DataFrame) else pd.DataFrame(data)
    assert not ({"anchor_id", "episode_id", "repository", "project_key", "first_message_id"} & set(df.columns))
    T.mkdir(parents=True, exist_ok=True)
    df.to_csv(T / ("history-" + name + ".csv"), index=False)


def write_private(df, directory, name):
    if directory is None:
        return
    path = directory.resolve()
    if path.is_relative_to(ROOT.parent) or path.is_relative_to(SRC):
        raise ValueError("Individual records require separate private storage")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.stat().st_mode & 0o077:
        raise ValueError("Private directory accessible to other users")
    out = path / (name + ".parquet")
    tmp = out.with_suffix(".tmp")
    df.to_parquet(tmp, index=False)
    tmp.chmod(0o600)
    tmp.replace(out)


def read_sources():
    req = pd.read_csv(RQ / "request_anchors.csv", dtype="string")
    bridge = pd.read_csv(EP / "episode_project_keys.csv", dtype="string")
    a = req.merge(bridge, on="episode_id", validate="many_to_one", how="left")
    assert len(a) == a.anchor_id.nunique() == 6869
    raw = pd.read_parquet(RAW / "source_v320_interaction_messages.parquet", columns=MKEY + [
        "author_id", "timestamp", "source_type", "pr_number", "issue_number", "mentee_id", "organization", "program_year"])
    assert not raw.duplicated(MKEY).any()
    role = pd.read_parquet(RAW / "source_v320_messages_verified_roles.parquet", columns=MKEY + [
        "primary_program_end", "is_bot", "is_mentee"])
    assert not role.duplicated(MKEY).any()
    a = a.rename(columns={"source_type": "archive_source_type", "request_timestamp": "archive_ts"})
    a = a.merge(raw, on=["project_key", "message_id"], how="left")
    # Commits can recur on multiple PRs. Resolve the retained 24-character anchor hash exactly.
    a["expected_id"] = [hashlib.sha256("|".join(v).encode()).hexdigest()[:24] for v in
                        a[MKEY].itertuples(index=False, name=None)]
    a = a[a.expected_id.eq(a.anchor_id)].drop(columns="expected_id").copy()
    assert len(a) == a.anchor_id.nunique() == 6869
    a = a.merge(role, on=MKEY, how="left", validate="one_to_one")
    co = pd.read_parquet(RAW / "source_v313_source_cohort.parquet", columns=["project_key", "mentee_login", "organization"]).rename(columns={"organization": "cohort_org"})
    a = a.merge(co, on="project_key", validate="many_to_one", how="left")
    a = a.rename(columns={"timestamp": "request_timestamp", "is_bot": "is_bot_request"})
    a["is_bot_request"] = a.is_bot_request.astype("boolean")
    a["repo"] = normalize(a.repository)
    a["request_author"] = normalize(a.author_id)
    a["focal"] = normalize(a.mentee_login)
    # Organization belongs to the roster; message metadata may omit it.
    a["organization"] = a.cohort_org.combine_first(a.organization)
    assert a.focal.notna().all()
    a["request_is_focal"] = a.focal.eq(a.request_author)
    a["archive_ts"] = timestamp(a.archive_ts)
    a["request_timestamp"] = timestamp(a.request_timestamp)
    threads = pd.read_parquet(RAW / "source_v320_interaction_threads.parquet",
                              columns=KEY + ["artifact_type", "artifact_number", "created_at", "closed_at", "merged_at"])
    threads = threads.drop_duplicates()
    assert not threads.duplicated(KEY).any()
    a = a.merge(threads, on=KEY, validate="many_to_one", how="left")
    op = raw[raw.source_type.isin(["issue_body", "pull_request_body"])][KEY+["author_id"]].copy()
    opener_groups = op.groupby(KEY).author_id
    op = opener_groups.first().where(opener_groups.nunique().eq(1)).rename("opener").reset_index()
    a = a.merge(op, on=KEY, validate="many_to_one", how="left")
    a["opener"] = normalize(a.opener)
    # Only timestamped messages confidently assigned to this very episode are witnesses.
    codes = parts(EP / "code_assignments")[["episode_id","message_id"]].dropna().drop_duplicates()
    epkeys = a[["episode_id"]+KEY].drop_duplicates()
    assert not epkeys.episode_id.duplicated().any()
    witness = codes.merge(epkeys, on="episode_id", validate="many_to_one").merge(
        raw[MKEY+["timestamp"]], on=MKEY, how="left", validate="many_to_one")
    lower = witness.groupby("episode_id").timestamp.max()
    a["episode_lower"] = a.episode_id.map(lower)
    assert (a.episode_lower >= a.request_timestamp).all()
    a["episode_end"] = pd.Series(pd.NaT, index=a.index, dtype="datetime64[ns, UTC]")
    a["endpoint_status"] = "lower bound only; timestamp absent"
    return a, raw, role, witness


def run(directory):
    os.umask(0o077)
    a, raw, role, witness = read_sources()
    print("Source-linked frame ready", len(a), flush=True)
    main_audit(a, raw, role, witness, directory)


def historical_counts(a, outcomes, events):
    frozen = pd.read_csv(SRC / "research/history/rcrc-v2.0-results/TABLE_RQ3_REQUEST_CENTERED_HORIZONS.csv",
                         dtype={"horizon_key": str}).set_index(["horizon_key", "measure"])
    o = outcomes.set_index("anchor_id").loc[a.anchor_id].copy()
    index = a.set_index("anchor_id").loc[o.index]
    assessable = boolcol(o.same_target_assessable)
    dates = events.pivot(index="anchor_id", columns="event", values="first_timestamp").reindex(o.index)
    present = events.pivot(index="anchor_id", columns="event", values="present_flag").reindex(o.index)
    for c in BASE:
        dates[c] = pd.to_datetime(dates[c].where(present[c]), utc=True)
    unresolved = boolcol(o.unresolved_named_condition_at_end)
    cycle_action = dates[["revision", "uptake"]].min(axis=1)
    full = cycle_action.notna() & dates.renewed_response.gt(cycle_action)
    strict = dates.human_verification.notna() & dates.evaluative_closure.ge(dates.human_verification) & ~unresolved
    rows = []
    closure_rows = []
    for horizon in ["bounded"] + [str(d) for d in DAYS]:
        if horizon == "bounded":
            eligible = pd.DataFrame({e: boolcol(o[e+"__bounded"]) for e in BASE}, index=o.index)
        else:
            cutoff = index.request_timestamp + pd.Timedelta(days=int(horizon))
            eligible = dates[BASE].le(cutoff, axis="index") & np.broadcast_to(assessable.values[:,None], dates[BASE].shape)
        ordered_candidates = eligible.human_verification & eligible.evaluative_closure & dates.evaluative_closure.ge(dates.human_verification)
        closure_rows.append(dict(window=horizon,assessable=int(assessable.sum()),ordered_verification_and_closure=int(ordered_candidates.sum()),
                                 suppressed_by_final_unresolved_flag=int((ordered_candidates & unresolved).sum()),
                                 strict_positive=int((ordered_candidates & ~unresolved).sum())))
        eligible["full_cycle"] = full & eligible.renewed_response & (eligible.uptake | eligible.revision)
        eligible["strict_verified_positive_closure"] = strict & eligible.human_verification & eligible.evaluative_closure
        for e in BASE + COMPOSITES:
            result = eligible[e]
            old = int(frozen.loc[(horizon,e),"count"]) if (horizon,e) in frozen.index else np.nan
            saved_name = e+"__"+horizon
            differences = int((result!=boolcol(o[saved_name])).sum()) if saved_name in o else np.nan
            rows.append({"window":horizon,"measure":e,"anchors":len(o),"global_assessable":int(assessable.sum()),
                         "positive":int(result.sum()),"historical_public_count":old,"saved_record_flag_disagreements":differences,
                         "event_time_reconstruction":("stored boundary flags" if horizon=="bounded" and e in BASE else
                                                     "derived from stored boundary flags" if horizon=="bounded" else "event timestamps with full-window labels")})
    table = pd.DataFrame(rows)
    assert table.saved_record_flag_disagreements.dropna().eq(0).all()
    assert table.dropna(subset="historical_public_count").eval("positive == historical_public_count").all()
    publish("windows",table)
    publish("end-flag-ablation",closure_rows)


def event_audit(a, raw, role, o):
    events = parts(RQ/"event_history")
    assert len(events) == 8 * len(a) and not events.duplicated(["anchor_id","event"]).any()
    events["present_flag"] = boolcol(events.present)
    events["first_timestamp"] = timestamp(events.first_timestamp)
    historical_counts(a, o, events)
    scored = events[events.present_flag].merge(a.drop(columns=["message_id"]),on=["anchor_id","episode_id"],validate="many_to_one")
    scored["message_id"] = scored.first_message_id
    source = raw[MKEY+["source_type","author_id","timestamp"]].rename(columns={
        "source_type":"event_source","author_id":"event_author","timestamp":"source_time"})
    verified = role[MKEY+["is_bot"]].rename(columns={"is_bot":"is_bot_event"})
    scored = scored.merge(source,on=MKEY,how="left",validate="many_to_one",indicator="source_join").merge(
        verified,on=MKEY,how="left",validate="many_to_one")
    scored["is_bot_event"] = scored.is_bot_event.astype("boolean")
    scored["event_author"] = normalize(scored.event_author)
    scored["correct_scope"] = scored.source_join.eq("both")
    scored["clock_match"] = scored.first_timestamp.eq(scored.source_time)
    scored["strict_later"] = scored.source_time.gt(scored.request_timestamp)
    scored["anchor_cites_itself"] = scored.message_id.eq(scored.request_message_id)
    def actor(r):
        if pd.isna(r.event_author):return "unknown"
        if r.is_bot_event is True or (pd.notna(r.is_bot_event) and bool(r.is_bot_event)):return "bot_flagged"
        if r.event_author==r.focal and r.event_author==r.request_author:return "focal_and_requester"
        if r.event_author==r.focal:return "focal_only"
        if r.event_author==r.request_author:return "requester_only"
        return "other_account"
    scored["actor_relation"] = [actor(row) for row in scored.itertuples(index=False)]
    grp = ["repo","artifact_type","artifact_number"]
    for name,keys in [("same_measure",grp+["event_source","message_id","event"]),
                      ("across_measures",grp+["event_source","message_id"])]:
        # Distinct request messages; repeated storage of an identical request is not another target.
        scored["request_count_"+name] = scored.groupby(keys,dropna=False).request_message_id.transform("nunique")
    o2 = o.set_index("anchor_id")
    scored["global_assessable"] = scored.anchor_id.map(boolcol(o2.same_target_assessable))
    scored["bounded"] = False
    for e in BASE:
        mask = scored.event.eq(e)
        scored.loc[mask,"bounded"] = scored.loc[mask,"anchor_id"].map(boolcol(o2[e+"__bounded"]))
    direct = scored[scored.global_assessable & scored.clock_match & scored.correct_scope]
    # Use stored cutoff classifications as *inequalities on time* only, never as corrected evidence.
    lo = direct[direct.bounded].groupby("episode_id").source_time.max()
    hi = direct[~direct.bounded].groupby("episode_id").source_time.min()
    a["episode_retrospective_lower"] = pd.concat([a.episode_lower,a.episode_id.map(lo)],axis=1).max(axis=1)
    a["episode_retrospective_upper_exclusive"] = a.episode_id.map(hi)
    conflict = a.episode_retrospective_lower.ge(a.episode_retrospective_upper_exclusive)
    assert not conflict.any(), "Conflicting boundary constraints. Keep only independent lower bounds if this fails."
    rows = []
    for (tag,e), g in scored.groupby(["global_assessable","event"]):
        rows.append(dict(global_assessable=tag,event=e,positive_records=len(g),exact_source=int(g.correct_scope.sum()),
            timestamp_matches=int(g.clock_match.sum()),strictly_after=int(g.strict_later.sum()),
            simultaneous=int(g.source_time.eq(g.request_timestamp).sum()),predates=int(g.source_time.lt(g.request_timestamp).sum()),
            anchor_message_reused=int(g.anchor_cites_itself.sum()),
            any_second_target_same_measure=int(g.request_count_same_measure.gt(1).sum()),
            any_second_target_any_measure=int(g.request_count_across_measures.gt(1).sum()),
            focal_author=int(g.event_author.eq(g.focal).sum()),requester_author=int(g.event_author.eq(g.request_author).sum()),
            bot_event=int(g.is_bot_event.fillna(False).sum())))
    publish("event-integrity",rows)
    publish("actor-source",scored.groupby(["event","actor_relation","event_source"],dropna=False).size().rename("positive_anchor_events").reset_index())
    rows=[]
    for win in ["bounded"]+[str(d) for d in DAYS]:
        pred=(direct.bounded if win=="bounded" else direct.source_time.le(direct.request_timestamp + pd.Timedelta(days=int(win))))
        inside = direct[pred]
        for e,g in inside.groupby("event"):
            expected = (g.event_author.eq(g.focal) if e in {"uptake","revision"} else
                        g.event_author.eq(g.request_author) if e in {"renewed_response","human_verification","approval","evaluative_closure"}
                        else pd.Series(True,index=g.index))
            strict = g.strict_later & expected & ~g.is_bot_event.fillna(True) & ~g.request_is_focal & ~g.is_bot_request.fillna(True) & g.artifact_type.eq("pull_request")
            rows.append(dict(window=win,measure=e,assessable_positive=len(g),on_pr=int(g.artifact_type.eq("pull_request").sum()),
                strictly_later=int(g.strict_later.sum()),expected_actor=int(expected.sum()),same_evidence_other_request=int(g.request_count_same_measure.gt(1).sum()),
                actor_time_pr_screen=int(strict.sum()),actor_time_pr_no_shared_citation=int((strict & g.request_count_same_measure.eq(1)).sum())))
    publish("historical-screens",rows)
    return scored


def scope_audit(a, raw, role, witness):
    rows=[]
    def add(key,n,den,unit):
        rows.append(dict(diagnostic=key,count=int(n),denominator=int(den),unit=unit))
    add("exact_hashed_request_and_source_link",len(a),6869,"anchor")
    add("request_archived_date_matches_source",a.archive_ts.eq(a.request_timestamp).sum(),len(a),"anchor")
    add("request_archived_source_type_matches",a.archive_source_type.eq(a.source_type).sum(),len(a),"anchor")
    add("focal_id_agrees_roster",normalize(a.mentee_id).eq(a.focal).sum(),len(a),"anchor")
    add("bot_flagged_request",a.is_bot_request.sum(),len(a),"anchor")
    add("focal_authored_request",a.request_is_focal.sum(),len(a),"anchor")
    add("pr_request",a.artifact_type.eq("pull_request").sum(),len(a),"anchor")
    add("pr_on_focal_opened_work",(a.artifact_type.eq("pull_request") & a.opener.eq(a.focal)).sum(),len(a),"anchor")
    add("request_incoming_nonbot_on_focal_pr",(a.artifact_type.eq("pull_request") & a.opener.eq(a.focal) & ~a.request_is_focal & ~a.is_bot_request).sum(),len(a),"anchor")
    add("unique_mapped_coded_message_episode_links",witness.timestamp.notna().sum(),len(witness),"code-evidence message–episode")
    add("independent_exact_end_stamps_available",a.episode_end.notna().sum(),len(a),"anchor")
    add("indexed_requests_with_witnessed_end_lower",a.episode_lower.notna().sum(),len(a),"anchor")
    add("lower_strictly_after_request",a.episode_lower.gt(a.request_timestamp).sum(),len(a),"anchor")
    add("retrospective_exclusive_upper_from_flags",a.episode_retrospective_upper_exclusive.notna().sum(),len(a),"anchor")
    add("retrospective_lower_after_witnessed_lower",a.episode_retrospective_lower.gt(a.episode_lower).sum(),len(a),"anchor")
    publish("source-scope",rows)
    rows=[]
    for name,subset in [("all local requests",a),("PR requests",a[a.artifact_type.eq("pull_request")]),
                           ("incoming on focal PR",a[a.artifact_type.eq("pull_request") & a.opener.eq(a.focal) & ~a.request_is_focal & ~a.is_bot_request])]:
        key=["repo","artifact_type","artifact_number"]
        art=subset.groupby(key).request_message_id.nunique()
        n=subset.groupby(key).request_message_id.transform("nunique")
        rows.append(dict(frame=name,anchor_rows=len(subset),canonical_artifacts=len(art),unique_artifact_request_messages=len(subset.drop_duplicates(key+["request_message_id"])),
            projects=subset.project_key.nunique(),organizations=subset.organization.nunique(),repos=subset.repo.nunique(),episodes=subset.episode_id.nunique(),
            multiple_request_artifacts=int(art.gt(1).sum()),anchor_rows_on_multi=int(n.gt(1).sum()),max_request_messages=int(art.max())))
    publish("request-density",rows)

    role_scope=role.merge(raw[MKEY+["timestamp"]],on=MKEY,how="left",validate="one_to_one")
    assert role_scope.timestamp.notna().all()
    raw_groups={k:v.timestamp.sort_values().array.asi8 for k,v in raw.merge(a[KEY].drop_duplicates(),on=KEY).groupby(KEY)}
    role_groups={k:v.timestamp.sort_values().array.asi8 for k,v in role_scope.merge(a[KEY].drop_duplicates(),on=KEY).groupby(KEY)}
    stats=[]
    for horizon in DAYS:
        counts=[]
        for row in a.itertuples(index=False):
            k=(row.project_key,row.repository,row.thread_id)
            start=row.request_timestamp.value;end=(row.request_timestamp+pd.Timedelta(days=horizon)).value
            rr,bb=role_groups[k],raw_groups[k]
            before=np.searchsorted(rr,start,side="left")
            role_post=np.searchsorted(rr,end,side="right")-np.searchsorted(rr,start,side="right")
            raw_post=np.searchsorted(bb,end,side="right")-np.searchsorted(bb,start,side="right")
            combined=min(3,before)+np.searchsorted(rr,end,side="right")-before
            native_combined=min(3,np.searchsorted(bb,start,side="left"))+np.searchsorted(bb,end,side="right")-np.searchsorted(bb,start,side="left")
            counts.append((role_post,raw_post,combined,native_combined))
        counts=np.asarray(counts);e=a.request_timestamp+pd.Timedelta(days=horizon)
        stats.append(dict(days=horizon,requests=len(a),inside_original_calendar=int(e.le(a.primary_program_end).sum()),
            past_original_calendar=int(e.gt(a.primary_program_end).sum()),role_at_least_one_later=int((counts[:,0]>0).sum()),
            raw_at_least_one_later=int((counts[:,1]>0).sum()),raw_more_later=int((counts[:,1]>counts[:,0]).sum()),
            role_transcript_over_90_if_cut_here=int((counts[:,2]>90).sum()),
            raw_transcript_over_90_if_cut_here=int((counts[:,3]>90).sum()),
            historical_30d_cap_affected=int((counts[:,3]>90).sum()) if horizon==30 else np.nan))
    publish("source-window",stats)


def theme_checks():
    historic=SRC/"research/history/rcrc-v2.0-results"
    th=parts(EP/"theme_assessments"); th["present"]=boolcol(th.present)
    obs=th.groupby("theme_id").present.agg(["sum","count"])
    published=pd.read_csv(historic/"TABLE_RQ1_THEME_PREVALENCE.csv").set_index("theme_id")
    assert (obs["sum"]==published.n_present).all() and (obs["count"]==published.n_episodes).all()
    wide=th.pivot(index="episode_id",columns="theme_id",values="present")
    old=pd.read_csv(historic/"TABLE_RQ1_THEME_OVERLAP.csv").set_index("theme_id")
    matches=0
    for x in wide:
        for y in wide:
            rate=float(wide[x].mean()) if x==y else (wide[x]&wide[y]).sum()/(wide[x]|wide[y]).sum()
            matches+=int(np.isclose(rate,old.loc[x,y]))
    assert matches==36
    publish("other-reconstructions",[dict(item="RQ1 prevalence counts",verified=6,total=6),
                                    dict(item="RQ1 pairwise overlap cells",verified=matches,total=36)])


def main_audit(a, raw, role, witness, directory):
    o=parts(RQ/"outcomes")
    scored=event_audit(a,raw,role,o)
    scope_audit(a,raw,role,witness)
    theme_checks()
    write_private(a,directory,"request-frame")
    write_private(scored,directory,"historical-positive-events")
    print("Verified 40 historical outcome margins, 6 theme counts and 36 overlap cells.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path)
    run(parser.parse_args().private)
