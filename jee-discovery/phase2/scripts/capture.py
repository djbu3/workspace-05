"""Hold recipient repository links and calendar fixed while changing the source of the record."""
from common import ROOT,load,REVIEW,csv,mean_ci
import hashlib,json
import numpy as np
import pandas as pd

def run(co,rc,pair):
    rr=rc[rc.pr.notna()&rc.owner.notna()&rc.actor.notna()&rc.actor.ne(rc.owner)&rc.source_type.isin(REVIEW)].copy()
    rr=rr.rename(columns={"project_key":"source","focal":"donor","org":"source_org","strict":"source_strict"})
    first=rc[rc["self"]&rc.pr.notna()].groupby(["project_key","pr"]).ts.min().rename("donor_start")
    rr=rr.join(first,on=["source","pr"])
    targets=pair.join(co[["focal","org","year"]],on="project_key").rename(columns={"focal":"actor","strict":"target_strict"}).dropna(subset=["actor"])
    hits=rr.merge(targets,on=["repo","year","actor"],how="inner",validate="m:m")
    hits["personal"]=hits.project_key.eq(hits.source)
    hits["independent"]=hits.actor.ne(hits.donor)&hits.ts.gt(hits.donor_start)
    hits["same_org"]=hits.independent&hits.source_org.eq(hits.org)
    active=rc[rc["self"]&rc.source_type.isin(REVIEW)]
    ids=["project_key","repo","thread_id","message_id"]
    output=[]
    for scope,events,aa in [("broad",hits,active),("strict",hits[hits.target_strict],active[active.strict])]:
        pop=co[["org","focal","year"]].copy()
        for label,main in [("roster",pop),("retained",pop[pop.index.isin(pair.loc[pair.strict if scope=="strict" else pair.strict.notna(),"project_key"])]),
                           ("review_active",pop[pop.index.isin(aa.project_key)]),("one_earliest_placement_per_known_account",pop.dropna(subset="focal").sort_values(["year","project_key"]).drop_duplicates("focal"))]:
            own=events[events.personal&events.project_key.isin(main.index)].drop_duplicates(ids)
            oset=set(own.project_key)
            for source,mask in [("any_collection",events.personal|events.actor.ne(events.donor)),("other_already_engaged",events.personal|events.independent),("same_org_other_already_engaged",events.personal|events.same_org)]:
                ee=events[mask&events.project_key.isin(main.index)].drop_duplicates(ids)
                found=set(ee.project_key)
                q=main[["org"]].copy();q["new"]=q.index.isin(found-oset)
                g=q.groupby("org").new.agg(["size","sum"])
                left=(q.new.sum()-g["sum"])/(len(q)-g["size"])
                output.append(dict(scope=scope,frame=label,evidence=source,base_positive=len(oset),union_positive=len(found),
                                    base_actions=len(own),union_actions=len(ee),base_placement_prs=len(own.drop_duplicates(["project_key","pr"])),
                                    union_placement_prs=len(ee.drop_duplicates(["project_key","pr"])),new_positive=len(found-oset),organizations_with_new=int((g["sum"]>0).sum()),
                                    leave_one_org_min=left.min(),leave_one_org_max=left.max(),**mean_ci(q,"new")))
    csv("B-collection-perspective",output)
if __name__=="__main__":
    assert hashlib.sha256((ROOT/"protocol/CAPTURE.md").read_bytes()).hexdigest()==json.loads((ROOT/"protocol/capture-freeze.json").read_text())["sha256"]
    c,r,f,p=load();run(c,f,p)

