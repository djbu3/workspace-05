"""Match the prospective follow-up action to the exact open artifact at the landmark."""
import hashlib,json
import numpy as np
import pandas as pd
from common import ROOT,OUT,table,load,distinct_pr,csv,mean_ci
from structure import landmark
def run(co,raw,rc,pair):
    threads=table("source_v320_interaction_threads",["repository","pr_number","task_state","merged_at","closed_at"])
    threads["pr"]=distinct_pr(threads)
    threads["stop"]=pd.concat([pd.to_datetime(threads[k],utc=True,errors="coerce") for k in ("merged_at","closed_at")],axis=1).min(axis=1)
    threads["open_state"]=threads.task_state.astype("string").str.lower().eq("open")
    status=threads.groupby("pr").agg(stop=("stop","min"),open_state=("open_state","any"))
    out=[]
    for strict in [False,True]:
        scope="strict" if strict else "all_links"
        risk=landmark(co,raw,rc,pair,strict)
        use=rc[rc.strict] if strict else rc
        links=(pair[pair.strict] if strict else pair).join(co[["focal","year","start"]],on="project_key")
        targets=links[links.project_key.isin(risk.index)]
        donors=use[use["self"]&use.owner.notna()&use.pr.notna()&use.day.between(0,27)][["focal","owner","repo","pr","year"]].drop_duplicates().rename(columns={"focal":"donor"})
        occ=targets.merge(donors,on=["repo","year"],how="inner");occ=occ[occ.focal.ne(occ.donor)&occ.focal.ne(occ.owner)].drop_duplicates(["project_key","pr"]).join(status,on="pr")
        boundary=occ.start+pd.Timedelta(days=28)
        open_=occ[occ.stop.ge(boundary)|(occ.stop.isna()&occ.open_state)].copy()
        assert set(open_.project_key)==set(risk.index[risk.open_prs>0])
        closed=occ[occ.stop.lt(boundary)]
        closedonly=set(closed.project_key)-set(open_.project_key)-set(occ.loc[occ.stop.isna()&~occ.open_state,"project_key"])
        later=use[use.out&use.day.between(28,55)]
        byrepo=open_[["project_key","repo"]].drop_duplicates().merge(later,on=["project_key","repo"],how="inner")
        exact=open_[["project_key","pr","stop"]].merge(later,on=["project_key","pr"],how="inner")
        exact_open=exact[exact.stop.isna()|exact.ts.lt(exact.stop)]
        q=risk[risk.open_prs.gt(0)][["org","outcome"]].copy()
        for name,val in [("any_later_review",q.outcome),("same_identified_repository",q.index.isin(byrepo.project_key)),("same_identified_PR",q.index.isin(exact.project_key)),
                         ("same_PR_before_close",q.index.isin(exact_open.project_key))]:
            q[name]=val
            out.append(dict(scope=scope,frame="open_signal",metric=name,positive=int(q[name].sum()),**mean_ci(q,name)))
        q["difference"]=q.same_PR_before_close.astype(int)-q.outcome.astype(int)
        out.append(dict(scope=scope,frame="open_signal",metric="same_open_PR_minus_any",positive=None,**mean_ci(q,"difference")))
        q=risk[risk.index.isin(closedonly)]
        out.append(dict(scope=scope,frame="only_dated_closed_donor_PRs",metric="any_later_review",positive=int(q.outcome.sum()),**mean_ci(q,"outcome")))
    csv("B-same-artifact-uptake",out)
if __name__=="__main__":
    assert hashlib.sha256((ROOT/"protocol/ARTIFACT-UPTAKE.md").read_bytes()).hexdigest()==json.loads((ROOT/"protocol/artifact-freeze.json").read_text())["sha256"]
    run(*load())
