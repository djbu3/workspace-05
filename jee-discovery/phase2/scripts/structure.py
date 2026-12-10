"""B/C: linkage decomposition, prospective measurement at week four, and event order."""
from collections import defaultdict
import re
import numpy as np
import pandas as pd
from common import REVIEW, SPEC, table, csv, mean_ci, boot, norm, distinct_pr, clean_text

def binary_difference(frame):
    p=frame.copy()
    p["ey"]=(p.exposed&p.outcome).astype(int);p["uy"]=(~p.exposed&p.outcome).astype(int)
    p["en"]=p.exposed.astype(int);p["un"]=(~p.exposed).astype(int)
    grp=p.groupby("org")[["ey","en","uy","un"]].sum()
    ey,en,uy,un=grp.sum()
    row=dict(n=len(p),organizations=len(grp),exposed=int(en),positive_exposed=int(ey),comparison=int(un),positive_comparison=int(uy))
    if en and un:
        v,l,h=boot(grp,lambda a:a[0]/a[1]-a[2]/a[3])
        row.update(estimate=float(v),lo=float(l),hi=float(h))
    return row

def decomposition(co,rc):
    active=rc[rc["self"]&rc.source_type.isin(REVIEW)]
    ss=active[active.strict]
    p=co.loc[co.index.isin(active.project_key),["org","artifact_id"]].copy()
    p["all_n"]=1;p["all_y"]=p.index.isin(active.loc[active.out,"project_key"]).astype(int)
    p["strict_n"]=p.index.isin(ss.project_key).astype(int)
    p["common_y"]=p.all_y*p.strict_n
    p["strict_y"]=p.index.isin(ss.loc[ss.out,"project_key"]).astype(int)
    def parts(v):
        pa=v[1]/v[0];pc=v[3]/v[2];ps=v[4]/v[2]
        return np.array([pa,pc,ps,pc-pa,ps-pc,ps-pa])
    rows=[]
    for name,q in [("all",p),("artifact_identity",p[p.artifact_id]),("other_identity",p[~p.artifact_id])]:
        vals=q.groupby("org")[["all_n","all_y","strict_n","common_y","strict_y"]].sum()
        center,lo,hi=boot(vals,parts)
        for j,metric in enumerate(["all_rate","broad_rate_same_strict_placements","strict_rate","selection_difference","within_placement_difference","total_difference"]):
            rows.append(dict(scope=name,metric=metric,all_n=int(q.all_n.sum()),all_y=int(q.all_y.sum()),strict_n=int(q.strict_n.sum()),common_y=int(q.common_y.sum()),strict_y=int(q.strict_y.sum()),organizations=len(vals),estimate=center[j],lo=lo[j],hi=hi[j]))
    csv("B-strict-decomposition",rows)
    cells=p.groupby(["strict_n","all_y","strict_y"]).size().rename("placements").reset_index()
    csv("B-strict-membership",cells)
    # Verify that the reported components do not merely arise from a different fixed numerator.
    assert int(p.all_y.sum())==229 and int(p.strict_y.sum())==85

def landmark(co,raw,rc,pair,strict):
    use=rc[rc.strict] if strict else rc
    links=pair[pair.strict] if strict else pair
    links=links.join(co[["year","focal"]],on="project_key")
    pre=use[use.day.between(0,27)]
    active=pre[pre["self"]].groupby("project_key").size()
    cohort=co.loc[co.index.isin(links.project_key)&co.index.isin(active.index)&~co.index.isin(pre.loc[pre.out,"project_key"]),["year","focal","org"]].copy()
    cohort["base_events"]=cohort.index.map(active)
    cohort["volume_bin"]=np.where(cohort.base_events>=5,"5+","1-4")
    cohort["pre_out"]=cohort.index.isin(raw.loc[raw.day.between(-28,-1)&raw.out,"project_key"])
    later=use[use.day.between(28,55)&use.out]
    cohort["outcome"]=cohort.index.isin(later.project_key)
    threads=table("source_v320_interaction_threads",["repository","pr_number","task_state","closed_at","merged_at","created_at"])
    threads["pr"]=distinct_pr(threads)
    closed=pd.to_datetime(threads.closed_at,utc=True,errors="coerce")
    merged=pd.to_datetime(threads.merged_at,utc=True,errors="coerce")
    threads["stop"]=pd.concat([closed,merged],axis=1).min(axis=1)
    threads["open_state"]=threads.task_state.astype("string").str.lower().eq("open")
    status=threads.dropna(subset="pr").groupby("pr").agg(stop=("stop","min"),observed_open=("open_state","any"))
    own_links=links.groupby("project_key").repo.agg(set).to_dict()
    linked=links.groupby(["year","repo"]).focal.agg(set).to_dict()
    donor=pre[pre["self"]&pre.pr.notna()&pre.owner.notna()].drop_duplicates(["year","repo","focal","pr"])
    donors={k:list(g[["focal","pr","owner"]].itertuples(index=False,name=None)) for k,g in donor.groupby(["year","repo"])}
    stop=status.stop.to_dict();opened=status.observed_open.to_dict()
    rows=[]
    for p,r in cohort.iterrows():
        day28=co.at[p,"start"]+pd.Timedelta(days=28)
        others=set();possible=set();unknown=set();seen_coplacement=False
        for repo in own_links[p]:
            label=(r.year,repo)
            seen_coplacement |= bool(set(linked[label])-{r.focal})
            for person,pr,owner in donors.get(label,[]):
                if person==r.focal or owner==r.focal: continue
                others.add(pr)
                end=stop.get(pr,pd.NaT)
                if (pd.notna(end) and end>=day28) or (pd.isna(end) and opened.get(pr,False)): possible.add(pr)
                elif pd.isna(end): unknown.add(pr)
        rows.append((p,seen_coplacement,len(others),len(possible),len(unknown)))
    v=pd.DataFrame(rows,columns=["project_key","coobserved","donor_prs","open_prs","undated_prs"]).set_index("project_key")
    return cohort.join(v)

def standardized(p,keys):
    ss=[]
    for k,g in p.groupby(keys,dropna=False):
        tables=g.groupby("exposed").outcome.agg(["sum","size"])
        if len(tables)!=2: continue
        rd=tables.at[True,"sum"]/tables.at[True,"size"]-tables.at[False,"sum"]/tables.at[False,"size"]
        ss.append((g.org.iloc[0],len(g),rd*len(g),int(tables.at[True,"size"]),int(tables.at[False,"size"])))
    if not ss: return dict(n=0,organizations=0,strata=0)
    d=pd.DataFrame(ss,columns=["org","n","num","exposed","comparison"])
    ci=boot(d.groupby("org")[["num","n"]].sum(),lambda a:a[0]/a[1])
    return dict(n=int(d.n.sum()),strata=len(d),organizations=d.org.nunique(),exposed=int(d.exposed.sum()),comparison=int(d.comparison.sum()),estimate=float(ci[0]),lo=float(ci[1]),hi=float(ci[2]))

def invitation(rc,raw,co):
    possible=rc[rc.other_pr&~rc["self"]&rc.actor.notna()&~rc.is_bot&rc.body.str.contains("@",regex=False,na=False)&rc.body.str.contains("review",case=False,regex=False,na=False)]
    prefix=r"(?:could|can|would|will)\s+you(?:\s+please)?\s+(?:re[- ]?)?review|please\s+(?:re[- ]?)?review|would\s+you\s+mind\s+reviewing"
    compiled={};candidates=[]
    for row in possible.itertuples():
        login=row.focal
        if login not in compiled:
            u=r"(?<![\w-])@"+re.escape(login)+r"(?![\w-])"
            compiled[login]=re.compile(u+r"[^.!?@]{0,70}?(?:"+prefix+r")|(?:request(?:ing)? (?:a |an? code )?review from|for (?:a |code )?review by|(?:can|could|would)\s+)"+r"\s*"+u+r"(?:\s+(?:please\s+)?review|\b[^.!?@]{0,25}\b(?:review|reviewing)\b)|(?:please review|could you review)[^.!?@]{0,48}"+u)
        if compiled[login].search(clean_text(row.body)): candidates.append((row.project_key,row.pr,row.ts,row.day))
    c=pd.DataFrame(candidates,columns=["project_key","pr","ts","day"]).sort_values("ts").drop_duplicates(["project_key","pr"])
    upcoming=raw[raw.out].groupby(["project_key","pr"]).ts.min().to_dict()
    stages=[]
    def stagesum(label,vals):
        stages.append(dict(stage=label,placement_prs=len(vals),placements=vals.project_key.nunique()))
    stagesum("candidate addressed text",c)
    c["first"]=pd.to_datetime([upcoming.get((p,pr),pd.NaT) for p,pr in c[["project_key","pr"]].itertuples(index=False,name=None)],utc=True)
    before=c[c["first"].isna()|c["first"].gt(c.ts)].copy();stagesum("first addressed text before any captured action on PR",before)
    eligible=before[before.ts+pd.Timedelta(days=14)<before.project_key.map(co.end)].copy()
    stagesum("with complete 14d standard calendar",eligible)
    eligible["later"]=eligible["first"].le(eligible.ts+pd.Timedelta(days=14)) & eligible["first"].gt(eligible.ts)
    stagesum("outgoing on same PR within 14d",eligible[eligible.later])
    csv("B-invitation-candidates",stages)

def study_b(co,raw,rc,pair):
    decomposition(co,rc)
    results=[];flow=[]
    for strict in [False,True]:
        scope="strict" if strict else "all_links"
        p=landmark(co,raw,rc,pair,strict)
        for key,cond in [("risk_set",p.base_events>0),("other_placement_linked",p.coobserved),("any_donor_pr",p.donor_prs>0),
                         ("plausibly_open_donor_pr",p.open_prs>0),("undated_donor_pr",p.undated_prs>0),
                         ("at_least_one_undated_and_no_open",p.undated_prs.gt(0)&p.open_prs.eq(0)),("prior_recorded_outgoing",p.pre_out)]:
            q=p[cond];flow.append(dict(scope=scope,stage=key,placements=len(q),organizations=q.org.nunique(),later_outgoing=int(q.outcome.sum())))
        for sub,q in [("all",p),("coobserved",p[p.coobserved]),("exclude_pre_out",p[~p.pre_out])]:
            q=q.copy()
            for signal in ["open_prs","donor_prs"]:
                q["exposed"]=q[signal].gt(0)
                results.append(dict(scope=scope,subset=sub,signal=signal,comparison_method="crude",**binary_difference(q)))
                for name,cols in [("within_org_year",["org","year"]),("within_org_year_volume",["org","year","volume_bin"])]:
                    results.append(dict(scope=scope,subset=sub,signal=signal,comparison_method=name,**standardized(q,cols)))
    csv("B-landmark-flow",flow);csv("B-landmark-comparisons",results);invitation(rc,raw,co)

def study_c(co,raw,rc,pair):
    acts={"PR opened":rc[rc["self"]&rc.source_type.eq("pull_request_body")],
          "commit attributed":rc[rc["self"]&rc.source_type.eq("commit_message")],
          "incoming":rc[rc.inc],"outgoing":rc[rc.out]}
    ts=acts["incoming"].groupby(["project_key","pr"]).ts.min().rename("incoming_time")
    response=rc[rc["self"]&rc.own_pr&rc.source_type.isin(REVIEW+["issue_comment"])].join(ts,on=["project_key","pr"])
    acts["later own-PR discussion"]=response[response.ts>response.incoming_time]
    first=co[["start","org"]].copy()
    for k,g in acts.items(): first[k]=g.groupby("project_key").ts.min()
    from itertools import combinations
    order=[]
    for a,b in combinations(acts,2):
        f=first.dropna(subset=[a,b]).copy()
        f["a_before"]=(f[a]<f[b]).astype(int)
        order.append(dict(a=a,b=b,a_first=int(f.a_before.sum()),b_first=int((f[a]>f[b]).sum()),tied=int((f[a]==f[b]).sum()),**mean_ci(f,"a_before")))
    csv("C-event-orders",order)
    sig=[]
    for k,g in acts.items():
        for period,(lo,hi) in {"weeks1_4":(0,27),"weeks5_8":(28,55),"week9_to_end":(56,92)}.items():
            s=g[g.day.between(lo,hi)]
            sig.append(dict(action=k,period=period,placements=s.project_key.nunique(),accounts=s.focal.nunique(),action_rows=len(s)))
    csv("C-activity-windows",sig)
    early=set(rc.loc[rc["self"]&rc.day.between(0,27),"project_key"]);risk=early-set(acts["outgoing"].loc[acts["outgoing"].day<28,"project_key"])
    pre=raw[raw.day.between(-28,-1)];prereview=set(pre.loc[pre.out,"project_key"]);preactive=set(pre.loc[pre["self"],"project_key"])
    o=acts["outgoing"].sort_values(["ts","message_id"])
    detected=o.groupby("project_key").day.min()
    timings=[]
    for label,ids in [("input_roster",set(co.index)),("prewindow_active",preactive),("prewindow_outgoing",prereview),("no_prewindow_outgoing_observed",set(co.index)-prereview),("landmark_risk",risk)]:
        pp=co.loc[co.index.isin(ids),["org"]].copy();pp["event_day"]=pp.index.map(detected)
        entry=28 if label=="landmark_risk" else 0
        for end in [28,56,91]:
            if end<=entry: continue
            pp["yes"]=pp.event_day.ge(entry)&pp.event_day.lt(end)
            timings.append(dict(frame=label,from_day=entry,to_day_exclusive=end,positives=int(pp.yes.sum()),**mean_ci(pp,"yes")))
    csv("C-fixed-risk",timings)
    distinct=o.drop_duplicates(["project_key","pr"]).sort_values(["ts","message_id"])
    repeat=distinct.groupby("project_key").nth(1)
    recv_pair=set(zip(acts["incoming"].project_key,acts["incoming"].actor))
    same=o.apply(lambda r:(r.project_key,r.owner) in recv_pair,axis=1)
    metrics=[("outgoing_placements",len(detected)),("positive_only_first_day_q25",float(detected.quantile(.25))),("positive_only_median_first_day",float(detected.median())),
             ("positive_only_first_day_q75",float(detected.quantile(.75))),("recorded_preprogram_activity_placements",len(preactive)),("recorded_preprogram_cross_review_placements",len(prereview)),
             ("during_positive_also_pre_cross",len(prereview&set(detected.index))),("second_distinct_outgoing_pr",len(repeat)),("incoming_actor_also_outgoing_opener_any_order_placements",o.loc[same,"project_key"].nunique())]
    csv("C-trajectory-counts",[{"metric":k,"value":v} for k,v in metrics])

