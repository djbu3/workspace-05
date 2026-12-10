"""Intersect already-completed stage labels with independent prefix evidence. No model usage."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from cutoffs import BASE, CONVERSATION, DEFAULT_PRIVATE, SOURCE, DAYS, eligible

MAP = {
    "uptake": ("acknowledgment", "focal_conversation"),
    "revision": ("revision_claim", "focal_commit_same_pr"),
    "renewed_response": ("requester_linked_followup", "requester_any_followup"),
    "human_verification": ("explicit_check_report", "requester_any_followup"),
}
FKEY=["project_key","repository","thread_id"]
def run(private):
    frame=pd.read_parquet(private/"request-frame.parquet")
    frame["eligible"]=eligible(frame)
    reports=pd.read_parquet(private/"cutoff-evidence.parquet")
    annotations=pd.read_csv(private/"annotation-evidence.csv",dtype={"first_message_id":str})
    rows=annotations.merge(frame,on="anchor_id",validate="many_to_one")
    raw=pd.read_parquet(SOURCE/"source_v320_interaction_messages.parquet",columns=FKEY+["message_id","author_id","source_type"])
    raw=raw.rename(columns={"message_id":"first_message_id","author_id":"event_actor","source_type":"event_kind"})
    rows=rows.merge(raw,on=FKEY+["first_message_id"],how="left",validate="many_to_one")
    rows["event_actor"]=rows.event_actor.str.strip().str.lower()
    rows["t"]=pd.to_datetime(rows.first_timestamp,utc=True,format="mixed")
    rows["support_end"]=pd.to_datetime(rows.evidence_max_timestamp,utc=True,format="mixed")
    rows["physical_request"]=rows.request_message_id
    post=rows.t>rows.request_timestamp
    collision_key=["repo","artifact_type","artifact_number","event","first_message_id"]
    count=rows.loc[post].groupby(collision_key).physical_request.nunique().rename("targets")
    rows=rows.join(count,on=collision_key)
    # This filter is diagnostic: both agreement and other historical target assignments look ahead.
    rows=rows.loc[rows.eligible & rows.event.isin(MAP)].copy()
    results=[]
    for day in DAYS:
        evidence=reports.loc[reports.horizon==f"{day}d"].set_index("anchor_id")
        for event,(direct,broad) in MAP.items():
            d=rows[rows.event==event].copy()
            cutoff=d.request_timestamp+pd.Timedelta(days=day)
            historical=d.t.le(cutoff)
            timely=historical & d.strict_post
            source= d.event_actor.eq(d.focal) if event in ("uptake","revision") else d.event_actor.eq(d.request_author)
            if event=="revision":
                source &= d.event_kind.eq("commit_message")
            else:
                source &= d.event_kind.isin(CONVERSATION)
            aligned=timely & d.support_end.le(cutoff) & d.exact_anchor_only & source
            consensus=aligned & d.primary_same_first & d.audit_same_first
            exclusive=consensus & d.targets.eq(1)
            ids=set(d.loc[exclusive,"anchor_id"])
            direct_ids=set(evidence.index[evidence[direct].eq(1)])
            broad_ids=set(evidence.index[evidence[broad].eq(1)])
            results.append(dict(day=day,historical_event=event,eligible_anchors=len(evidence),
                historical_first_by_cutoff=int(historical.sum()),strictly_after_request=int(timely.sum()),
                cited_by_cutoff_anchor_actor_and_source=int(aligned.sum()),also_same_primary_audit_first=int(consensus.sum()),
                also_no_reused_first_same_measure=len(ids),prefix_structured_metric=direct,
                prefix_structured=int(len(direct_ids)),overlap_with_filtered_historical=len(ids&direct_ids),
                broad_same_pr_metric=broad,broad_same_pr=len(broad_ids)))
    pd.DataFrame(results).to_csv(BASE/"tables"/"reuse-evidence-windows.csv",index=False)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private",type=Path,default=DEFAULT_PRIVATE)
    run(parser.parse_args().private)
