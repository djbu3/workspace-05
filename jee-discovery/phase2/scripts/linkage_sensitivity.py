"""Organization and repeated-account sensitivity for the two linkage components."""
import numpy as np
import pandas as pd
from common import load,csv,REVIEW,boot,table
def calculate(co,rc):
    a=rc[rc["self"]&rc.source_type.isin(REVIEW)]
    p=co[["focal","year","org"]].copy();p["A"]=p.index.isin(a.project_key).astype(int);p["Y"]=p.index.isin(a.loc[a.out,"project_key"]).astype(int)
    p["S"]=p.index.isin(a.loc[a.strict,"project_key"]).astype(int);p["T"]=p.index.isin(a.loc[a.strict&a.out,"project_key"]).astype(int);p["C"]=p.Y*p.S
    p=p[p.A.eq(1)]
    out=[]
    def components(v):return np.array([v[1]/v[0],v[3]/v[2],v[4]/v[2],v[3]/v[2]-v[1]/v[0],(v[4]-v[3])/v[2],v[4]/v[2]-v[1]/v[0]])
    scopes=[("all",p),("one_earliest_active_placement_per_account",p.sort_values(["year","project_key"]).drop_duplicates("focal"))]
    scopes += [(str(yr),g) for yr,g in p.groupby("year")]
    for label,g in scopes:
        sums=g.groupby("org")[["A","Y","S","C","T"]].sum()
        pt,lo,hi=boot(sums,components)
        leave=np.array([components((sums.sum()-r).to_numpy()) for _,r in sums.iterrows()])
        for k,name in enumerate(["broad","common","strict","composition","within","total"]):
            out.append(dict(scope=label,metric=name,active=len(g),strict_active=int(g.S.sum()),clusters=len(sums),estimate=pt[k],lo=lo[k],hi=hi[k],leave_one_min=leave[:,k].min(),leave_one_max=leave[:,k].max()))
    csv("B-linkage-sensitivities",out)
    # The direction of each organization's difference across its own eligible placements.
    grp=p.groupby("org")[["A","Y","S","C","T"]].sum()
    rows=[]
    for minimum in [1,5,10]:
        v=grp[grp.S>=minimum];delta=v["T"]/v.S-v.Y/v.A;within=(v["T"]-v.C)/v.S
        rows.append(dict(min_strict_active=minimum,sites=len(v),lower=(delta<0).sum(),same=delta.eq(0).sum(),higher=(delta>0).sum(),within_loss_sites=(within<0).sum(),median_site_difference=delta.median()))
    csv("B-within-site-distribution",rows)
    # Stratification or response-specific linkage in the historical request analysis.
    from common import SRC
    folder=SRC/"labels/rq3-request/v2.0.0"
    map_=pd.read_csv(SRC/"labels/rcrc-episode/v2.0.0/episode_project_keys.csv",dtype="string")
    an=pd.read_csv(folder/"request_anchors.csv",dtype="string")
    ev=pd.concat([pd.read_csv(f,dtype="string") for f in sorted((folder/"event_history").glob("part-*.csv"))])
    rev=ev[ev.event.eq("revision")&ev.present.eq("True")].merge(map_,on="episode_id",validate="m:1").merge(an[["anchor_id","request_timestamp"]],on="anchor_id",validate="m:1")
    m=table("source_v320_interaction_messages",["project_key","message_id","source_type","timestamp"])
    m=m.drop_duplicates(["project_key","message_id"]);m.message_id=m.message_id.astype("string")
    rev=rev.merge(m,left_on=["project_key","first_message_id"],right_on=["project_key","message_id"],how="left",validate="m:1")
    rev["after"]=pd.to_datetime(rev.timestamp,utc=True)>pd.to_datetime(rev.request_timestamp,format="mixed",utc=True)
    csv("audit-archived-revision-source",rev.groupby("source_type",dropna=False).agg(anchors=("anchor_id","size"),strictly_after=("after","sum")).reset_index())
if __name__=="__main__":
    c,r,f,p=load();calculate(c,f)

