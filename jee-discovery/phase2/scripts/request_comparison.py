"""Within-recipient and repository, compare two equally indexed PRs independent of later response."""
from collections import defaultdict
import hashlib,json
import pandas as pd
from common import ROOT,SRC,load,csv,REVIEW,table,distinct_pr,mean_ci
from supplement import invitation_union

def run(co,raw,rc,pair):
    frames,saved=invitation_union(co,raw,rc,pair,return_frames=True)
    invites=frames["either"];donor=set(zip(frames["independent_donor"].project,frames["independent_donor"].pr,frames["independent_donor"].ts))
    requests={}
    for p,u,pr,t in saved["either"]:
        if (p,pr) not in requests or requests[(p,pr)]>t:requests[(p,pr)]=t
    h=table("source_v320_interaction_threads",["repository","pr_number","task_state","closed_at","merged_at"])
    h["pr"]=distinct_pr(h)
    h["stop"]=pd.concat([pd.to_datetime(h[c],utc=True,errors="coerce") for c in ("merged_at","closed_at")],axis=1).min(axis=1)
    h["st"]=h.task_state.astype("string").str.lower().eq("open")
    stop=h.groupby("pr").stop.min().to_dict();opened=h.groupby("pr").st.any().to_dict()
    first=raw[raw.source_type.eq("pull_request_body")].groupby("pr").ts.min().to_dict()
    own=raw[raw.pr.notna()&raw.actor.isin(invites.focal)].groupby(["actor","pr"]).ts.min().to_dict()
    reviewed=raw[raw.pr.notna()&raw.actor.isin(invites.focal)&raw.source_type.isin(REVIEW)].groupby(["actor","pr"]).ts.min().to_dict()
    logs=rc[rc.pr.notna()&rc.owner.notna()&~rc.is_bot&rc.actor.notna()].drop_duplicates(["year","repo","thread_id","message_id"])
    byrepo={k:g for k,g in logs.groupby(["year","repo"])}
    span=pd.Timedelta(days=14);week=pd.Timedelta(days=7)
    rows=[];comparable=0
    for inv in invites.itertuples():
        repo=inv.pr.rsplit("#",1)[0];index=inv.ts;u=inv.focal;p=inv.project
        g=byrepo[(co.at[p,"year"],repo)]
        g=g[g.ts.ge(index-week)&g.ts.lt(index)&g.actor.ne(u)&g.owner.ne(u)]
        latest=g.groupby("pr").ts.max().to_dict()
        def good(pr):
            end=stop.get(pr,pd.NaT)
            return (pr in first and first[pr]<index and ((pd.notna(end) and index<end) or (pd.isna(end) and opened.get(pr,False))))
        if inv.pr not in latest or not good(inv.pr):continue
        comparable+=1
        def prior(pr):
            ts=own.get((u,pr));return ts is not None and ts<index
        def not_reviewed(pr):
            ts=reviewed.get((u,pr));return ts is None or ts>index
        def not_requested(pr):
            ts=requests.get((p,pr));return ts is None or ts>index
        ctrls=[pr for pr in latest if pr!=inv.pr and good(pr) and not_reviewed(pr) and not_requested(pr) and prior(pr)==prior(inv.pr)]
        if not ctrls:continue
        ctrl=min(ctrls,key=lambda pr:(abs(latest[pr]-latest[inv.pr]),abs(first[pr]-first[inv.pr]),pr))
        ctl=reviewed.get((u,ctrl),pd.NaT);cc=requests.get((p,ctrl),pd.NaT)
        rows.append(dict(org=inv.org,project=p,account=u,index_time=index,treated_pr=inv.pr,control_pr=ctrl,independent=(p,inv.pr,index) in donor,treated=bool(inv.yes),
                         control=pd.notna(ctl) and index<ctl<=index+span,crossover=pd.notna(cc) and index<cc<=index+span))
    d=pd.DataFrame(rows,columns=["org","project","account","index_time","treated_pr","control_pr","independent","treated","control","crossover"])
    out=[]
    for label,g in [("all",d),("donor_captured_treated_only",d[d.independent.astype(bool)])]:
        g=g.copy();g["delta"]=g.treated.astype(int)-g.control.astype(int)
        out.append(dict(frame=label,pooled_eligible=len(invites),pooled_with_recent_open_treated=comparable,placements=g.project.nunique(),
                        addressed_return=int(g.treated.sum()),comparison_return=int(g.control.sum()),
                        addressed_only=int((g.treated&~g.control).sum()),comparison_only=int((~g.treated&g.control).sum()),both=int((g.treated&g.control).sum()),
                        control_crossover_14d=int(g.crossover.sum()),unique_control_prs=g.control_pr.nunique(),**mean_ci(g,"delta")))
    csv("B-matched-addressed-requests",out)
    # Independently look up the selected endpoints in raw Parquet, using just actor, artifact, and date.
    import duckdb
    db=duckdb.connect(config={"threads":2,"memory_limit":"256MB"});db.register("selected",d)
    db.read_parquet(str(SRC/"data/census/source_v320_interaction_messages.parquet")).create_view("messages")
    sql="""with choices as (
        select account,index_time,treated_pr pr,treated reported,'addressed' arm from selected union all
        select account,index_time,control_pr pr,control reported,'comparison' arm from selected),
        reviews as (select distinct lower(trim(author_id)) actor,
            lower(trim(repository))||'#'||cast(cast(pr_number as bigint) as varchar) pr,timestamp t
            from messages where source_type in ('pull_request_review','review_comment') and lower(trim(author_id)) in (select account from selected)),
        checked as (select arm,reported,exists(select 1 from reviews r where r.pr=c.pr and r.actor=c.account
            and r.t>c.index_time and r.t<=c.index_time+interval 14 day) observed from choices c)
        select arm,count(*) as pairs,sum(cast(reported as int)) python_positive,
            sum(cast(observed as int)) raw_sql_positive,sum(cast(reported<>observed as int)) disagreement
            from checked group by arm order by arm"""
    checked=db.sql(sql).df();assert checked.disagreement.sum()==0
    csv("B-matched-outcome-check",checked)
    d["delta"]=d.treated.astype(int)-d.control.astype(int)
    g=d.groupby("org").delta.agg(["size","sum"])
    leave=(d.delta.sum()-g["sum"])/(len(d)-g["size"])
    people=d.groupby(["project","org"]).delta.mean().reset_index()
    csv("B-matched-influence",[dict(leave_one_org_min=leave.min(),leave_one_org_max=leave.max(),**mean_ci(people,"delta"))])
if __name__=="__main__":
    assert hashlib.sha256((ROOT/"protocol/REQUEST-COMPARISON.md").read_bytes()).hexdigest()==json.loads((ROOT/"protocol/request-freeze.json").read_text())["sha256"]
    run(*load())
