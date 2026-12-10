"""Reconstruct historical RQ2 observed transition counts and test message-key scope.

Threshold segments are alternative units. They never replace the original episode ends.
"""
import json
import numpy as np
import pandas as pd
from history import EP, KEY, MKEY, RAW, SRC, boolcol, parts, publish

HIST=SRC/"research/history/rcrc-v2.0-results"


def run():
    bridge=pd.read_csv(EP/"episode_project_keys.csv",dtype="string")
    th=parts(EP/"theme_assessments")
    th=th[boolcol(th.present)].merge(bridge,on="episode_id",validate="many_to_one")
    th["message_id"]=th.evidence_message_ids_json.map(json.loads)
    evidence=th[["project_key","theme_id","message_id"]].explode("message_id").dropna().drop_duplicates()
    evidence["bits"]=evidence.theme_id.str.slice(2).astype(int).map(lambda i: 1<<(i-1))
    ids=[f"TH{i}" for i in range(1,7)]
    reference=pd.read_csv(HIST/"TABLE_RQ2_BOUNDARY_SENSITIVITY.csv").set_index("gap_hours")
    transitions=pd.read_csv(HIST/"TABLE_RQ2_TRANSITION_PERMUTATION.csv").set_index(["gap_hours","from_theme","to_theme"])
    rows=[]
    for name,source in [("broader raw","source_v320_interaction_messages"),
                        ("role-filtered","source_v320_messages_verified_roles")]:
        frame=pd.read_parquet(RAW/(source+".parquet"),columns=MKEY+["timestamp"])
        frame=frame[frame.project_key.isin(bridge.project_key)].sort_values(KEY+["timestamp","message_id"])
        deltas=frame.groupby(KEY,sort=False).timestamp.diff().dt.total_seconds()/3600
        for scope,matchkeys in [("historical message ID",["message_id"]),("placement and message ID",["project_key","message_id"])]:
            tags=evidence.drop_duplicates(matchkeys+["theme_id"]).groupby(matchkeys).bits.sum().reset_index()
            q=frame.merge(tags,on=matchkeys,how="left",validate="many_to_one")
            assert np.array_equal(q.message_id,frame.message_id)
            q["bits"]=q.bits.fillna(0).astype(int)
            for gap in [48,72,120]:
                q["start"]=(deltas.gt(gap)|deltas.isna()).to_numpy()
                q["segment"]=q.start.cumsum()
                # An input may contain several evidence-bearing messages from the same process.
                distinct=q[["segment","bits"]].drop_duplicates()
                for j,tid in enumerate(ids):
                    distinct[tid]=(distinct.bits & (1<<j))>0
                seg=q.groupby("segment",sort=False).agg(project_key=("project_key","first"),thread_id=("thread_id","first"),ts=("timestamp","min"))
                seg=seg.join(distinct.groupby("segment")[ids].max()).reset_index().sort_values(["project_key","ts","thread_id","segment"])
                count=np.zeros((6,6),dtype=int)
                reentry=0
                for _,g in seg.groupby("project_key",sort=False):
                    v=g[ids].to_numpy(dtype=int)
                    if len(v)>1:
                        count+=v[:-1].T@v[1:]
                        runs=((v[1:]==1)&(v[:-1]==0)).sum(0)+v[0]
                        reentry+=int((runs>=2).any())
                truth=transitions.loc[gap].observed.unstack().loc[ids,ids].to_numpy()
                rows.append(dict(source=name,key_scope=scope,gap_hours=gap,
                    segments=len(seg),published_segments=int(reference.loc[gap,"n_segments"]),
                    reentry_projects=reentry,published_reentry_projects=int(reference.loc[gap,"projects_with_any_reentry"]),
                    matrix_cells_exact=int(np.equal(count,truth).sum()),matrix_cells=36,max_absolute_cell_difference=int(np.abs(count-truth).max())))
    publish("segmentation", rows)


if __name__=="__main__":
    run()
