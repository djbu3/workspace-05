"""Coverage, relationships, follow-up, archive linkage and independent annotation status."""
from common import SRC,OLD,REVIEW,table,csv,norm,mean_ci,boot
from pathlib import Path
import pandas as pd
import numpy as np

def audit(co,raw,rc,pair):
    rows=[]
    def add(field,metric,value):rows.append(dict(construct=field,measure=metric,value=value))
    for name,g in [("roster",co.reset_index()),("retained_links",pair.join(co[["focal","org"]],on="project_key")),
                   ("raw",raw),("in_window",rc),("received",rc[rc.inc]),("provided",rc[rc.out])]:
        add(name,"rows",len(g));add(name,"placements",g.project_key.nunique());add(name,"known_accounts",g.focal.nunique())
        if "pr" in g:
            add(name,"known_prs",g.pr.nunique());add(name,"unique_messages",len(g.drop_duplicates(["repo","thread_id","message_id"])))
            add(name,"missing_actor",int(g.actor.isna().sum()));add(name,"PR_rows_unknown_opener",int((g.pr.notna()&g.owner.isna()).sum()))
        if "ts" in g:
            add(name,"missing_timestamp",int(g.ts.isna().sum()))
        if "body" in g:
            add(name,"empty_or_missing_body",int(g.body.fillna("").str.strip().eq("").sum()))
    add("roster","placements_unknown_focal",int(co.focal.isna().sum()));add("roster","organizations",co.org.nunique())
    ppl=co.dropna(subset="focal").groupby("focal").agg(n=("org","size"),years=("year","nunique"),organizations=("org","nunique"))
    for name,mask in [("accounts_in_multiple_placements",ppl.n.gt(1)),("accounts_multiple_years",ppl.years.gt(1)),("accounts_multiple_organizations",ppl.organizations.gt(1))]:add("roster",name,int(mask.sum()))
    for name,g in [("received",rc[rc.inc]),("provided",rc[rc.out])]:
        partner="actor" if name=="received" else "owner"
        add(name,"unique_counterpart_accounts",g[partner].nunique());add(name,"placement_counterpart_pairs",len(g[["project_key",partner]].drop_duplicates()))
    t0=rc[rc.inc].groupby(["project_key","pr"]).ts.min().rename("received")
    for name,g in [("later_focal_text",rc[rc["self"]&rc.own_pr&rc.source_type.isin(REVIEW+["issue_comment"])]),
                   ("later_focal_commit",rc[rc["self"]&rc.own_pr&rc.source_type.eq("commit_message")])]:
        after=g.join(t0,on=["project_key","pr"]);after=after[after.ts>after.received]
        add(name,"placements",after.project_key.nunique());add(name,"placement_prs",len(after.drop_duplicates(["project_key","pr"])));add(name,"actions",len(after))
    add("received","placement_prs",len(t0))
    for tag,(lo,hi) in {"pre28":(-28,-1),"standard":(0,90),"post28":(91,118),"post90":(91,180)}.items():
        z=raw[raw.day.between(lo,hi)]
        for k,g in [("any",z),("focal",z[z["self"]]),("outgoing",z[z.out])]:
            add(tag,k+"_placements",g.project_key.nunique());add(tag,k+"_rows",len(g))
    for typ in ["primary","extended"]:
        k="post_"+typ
        h=table("source_v313_source_post_"+typ,["project_key","timestamp","program_end","event_type","event_id","graphql_any_truncation","followup_complete_90","followup_complete_180","followup_complete_365"])
        add(k,"rows",len(h));add(k,"event_bearing_placements",h.project_key.nunique());add(k,"truncated_rows",int(h.graphql_any_truncation.eq(True).sum()))
        ts=pd.to_datetime(h.timestamp,utc=True);end=pd.to_datetime(h.program_end,utc=True)
        add(k,"rows_before_nominal_end",int((ts<end).sum()))
        for day in [90,180,365]:
            flag=h["followup_complete_"+str(day)].eq(True)
            add(k,"placements_with_"+str(day)+"d_flag",h.loc[flag,"project_key"].nunique())
            ok=flag&h.graphql_any_truncation.eq(False)
            add(k,"placements_with_"+str(day)+"d_flag_untruncated_row",h.loc[ok,"project_key"].nunique())
        csv("audit-"+k+"-event-types",h.groupby("event_type").agg(rows=("project_key","size"),placements=("project_key","nunique")).reset_index())
    mentor=table("source_v313_source_mentor",["project_key","n_resolved_mentor_logins","formal_mentor_estimand_eligible"])
    add("mentors","resolved_placements",int(mentor.n_resolved_mentor_logins.gt(0).sum()))
    add("mentors","formal_estimand_eligible",int(mentor.formal_mentor_estimand_eligible.eq(True).sum()))
    probes=table("v322_interaction_search_audit",["query_type","query_success","confirmed_zero_results","collection_incomplete","search_api_ceiling_reached"])
    csv("audit-search-process",probes.groupby("query_type").agg(rows=("query_type","size"),succeeded=("query_success","sum"),confirmed_zero=("confirmed_zero_results","sum"),incomplete=("collection_incomplete","sum"),api_ceiling=("search_api_ceiling_reached","sum")).reset_index())
    ask=pd.read_csv(SRC/"labels/rq3-request/v2.0.0/request_anchors.csv",dtype="string")
    bridge=pd.read_csv(SRC/"labels/rcrc-episode/v2.0.0/episode_project_keys.csv",dtype="string")
    a=ask.merge(bridge,on="episode_id",how="left",validate="m:1")
    natural=set(zip(raw.project_key.astype(str),raw.message_id.astype(str)))
    pairkeys=set(co.index)
    add("archived_request","anchors",len(a));add("archived_request","episode_project_key_present",a.project_key.notna().sum());add("archived_request","project_key_in_roster",a.project_key.isin(pairkeys).sum())
    add("archived_request","exact_project_request_message_in_raw",sum((p,k) in natural for p,k in zip(a.project_key,a.request_message_id)))
    ev=pd.concat([pd.read_csv(f,dtype="string") for f in sorted((SRC/"labels/rq3-request/v2.0.0/event_history").glob("part-*.csv"))],ignore_index=True)
    ev=ev.merge(bridge,on="episode_id",how="left",validate="m:1")
    ev["has"]=ev.present.str.lower().eq("true")
    ev["exact_join"]=[(p,k) in natural for p,k in zip(ev.project_key,ev.first_message_id)]
    csv("audit-archived-events",ev.groupby("event").agg(anchor_event_rows=("event","size"),flagged=("has","sum"),first_message_in_raw_at_placement=("exact_join","sum")).reset_index())
    form=OLD/"private-human-audit"
    key=pd.read_csv(form/"case-key.csv")
    add("coding_sample","cases",len(key));add("coding_sample","placements",key.project_key.nunique());add("coding_sample","PRs",len(key.drop_duplicates(["repo","pr_number"])))
    w=1/key.action_inclusion_probability
    add("coding_sample","weight_effective_n_for_action_mean",round(w.sum()**2/(w*w).sum(),3))
    for which in ("A","B"):
        file=pd.read_csv(form/("reviewer-"+which+".csv"));assert set(file["case"])==set(key["case"])
        add("coding_sample","forms_with_any_rating_"+which,int(file.drop(columns="case").notna().any(axis=1).sum()))
    csv("audit-capability",rows)
    active=rc[rc["self"]&rc.source_type.isin(REVIEW)]
    orgs=co[["org","year"]].copy()
    orgs["retained"]=orgs.index.isin(pair.project_key);orgs["active"]=orgs.index.isin(active.project_key)
    orgs["out"]=orgs.index.isin(active.loc[active.out,"project_key"]);orgs["strict"]=orgs.index.isin(active.loc[active.strict,"project_key"])
    out=[]
    for name,ss in [("all_years",orgs)]+[(str(year),g) for year,g in orgs.groupby("year")]:
        g=ss.groupby("org").agg(roster=("year","size"),retained=("retained","sum"),active=("active","sum"),out=("out","sum"),strict=("strict","sum"))
        for threshold in [1,5,10]:
            sub=g[g.active>=threshold];rates=sub.out/sub.active
            out.append(dict(period=name,min_active=threshold,organizations=len(sub),placements_review_active=int(sub.active.sum()),
                q25=float(rates.quantile(.25)),median=float(rates.median()),q75=float(rates.quantile(.75)),all_zero=int(sub.out.eq(0).sum())))
    csv("audit-organization-variation",out)

