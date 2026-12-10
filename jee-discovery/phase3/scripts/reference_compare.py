"""Compare original A/B records and a separately acquired reference on the same PRs.
Run offline on approved private caches. Offer events and action records are independent channels.
"""
import argparse,json,sys
from collections import defaultdict
from pathlib import Path
import numpy as np
import pandas as pd
from api import dt
from collect_reference import digest
from design import SRC,SEED,roster
from episodes import assess

def old_index():
    f=pd.read_parquet(SRC/"data/census/source_v320_interaction_messages.parquet",columns=["project_key","repository","pr_number","message_id","author_id","source_type","timestamp","program_year"])
    f=f[f.pr_number.notna()].copy();f["repo"]=f.repository.astype("string").str.strip().str.lower()
    f["number"]=f.pr_number.astype(int);f["login"]=f.author_id.astype("string").str.strip().str.lower();f["ts"]=pd.to_datetime(f.timestamp,utc=True)
    messages={(int(y),str(repo),int(n)):g for (y,repo,n),g in f.groupby(["program_year","repo","number"])}
    t=pd.read_parquet(SRC/"data/census/source_v320_interaction_threads.parquet",columns=["project_key","repository","pr_number"])
    t=t[t.pr_number.notna()].copy().merge(roster()[["project_key","program_year"]],on="project_key",validate="many_to_one")
    t["repo"]=t.repository.astype("string").str.strip().str.lower()
    threads={(int(y),str(repo),int(n)):set(g.project_key) for (y,repo,n),g in t.groupby(["program_year","repo","pr_number"])}
    return messages,threads
def sufficient_clusters(d):
    return d.org.nunique()>=10 and "stratum" in d and d.groupby("stratum").org.nunique().ge(2).all()
def measure(records,field,site="org",weight="weight"):
    d=pd.DataFrame(records)
    if d.empty or field not in d:return dict(numerator=0,denominator=0,estimate=None,lo=None,hi=None,sites=0)
    d=d.dropna(subset=[field]).copy()
    if d.empty:return dict(numerator=0,denominator=0,estimate=None,lo=None,hi=None,sites=0)
    d["num"]=d[field].astype(float)*d[weight];g=d.groupby(site)[["num",weight]].sum().to_numpy()
    point=g[:,0].sum()/g[:,1].sum();lo=hi=None
    if sufficient_clusters(d):
        rng=np.random.default_rng(SEED);s=g[rng.integers(len(g),size=(2000,len(g)))].sum(axis=1);lo,hi=np.quantile(s[:,0]/s[:,1],[.025,.975])
    return dict(numerator=int(d[field].sum()),denominator=len(d),estimate=point,lo=lo,hi=hi,sites=len(g))
def difference(episodes,method):
    eligible=[q for q in episodes if q["primary"] and q["calendar_complete"] and q["any14"] is not None]
    d=pd.DataFrame(eligible)
    if d.empty:return dict(metric=method+"_source_PR_capture_answered_minus_unanswered",unit="first direct request",denominator=0)
    y=d.any14.astype(int);capture=d[method+"_seen"].astype(int);w=d.weight
    g=pd.DataFrame(dict(org=d.org,a=y*capture*w,b=y*w,c=(1-y)*capture*w,e=(1-y)*w)).groupby("org").sum().to_numpy()
    sums=g.sum(axis=0)
    def rd(v):return v[...,0]/v[...,1]-v[...,2]/v[...,3]
    point=lo=hi=None
    if sums[1]>0 and sums[3]>0:
        point=rd(sums)
        if sufficient_clusters(d) and d.groupby("any14").org.nunique().min()>=5:
            rng=np.random.default_rng(SEED);b=g[rng.integers(len(g),size=(2000,len(g)))].sum(axis=1);b=b[(b[:,1]>0)&(b[:,3]>0)]
            if len(b):lo,hi=np.quantile(rd(b),[.025,.975])
    return dict(metric=method+"_source_PR_capture_answered_minus_unanswered",unit="first direct request",denominator=len(d),
                answered=int(y.sum()),unanswered=int((1-y).sum()),estimate=point,lo=lo,hi=hi,sites=len(g))

def summarize(pairs,episodes,action_rows):
    rows=[]
    def add(label,g,field,unit):rows.append(dict(metric=label,unit=unit,**measure(g,field)))
    for method in ["A","B"]:
        rows.append(difference(episodes,method))
        valid_actions=[q for q in action_rows if q["C"] and q["action_pages_ok"]]
        add(method+"_event_recall_against_observed_C",valid_actions,method,"distinct placement-action (as originally timed)")
        add(method+"_event_recall_using_C_publication_clock",valid_actions,method+"_physical","distinct placement-action (reference clock)")
        add(method+"_event_miss_fraction_against_observed_C",[{**q,"miss":not q[method]} for q in valid_actions],"miss","distinct placement-action (as originally timed)")
        add(method+"_positive_event_agreement_with_C",[q for q in action_rows if q[method] and q["action_pages_ok"]],"C","distinct placement-action")
        add(method+"_reference_positive_among_apparent_PR_negatives",[q for q in pairs if not q[method+"_review"]],"review","placement-PR")
        confirmed=[q for q in pairs if q["reference_pages_ok"] and q["review"] is not None]
        add(method+"_apparent_PR_specificity",[{**q,"negative":not q[method+"_review"]} for q in confirmed if not q["review"]],"negative","C-negative placement-PR")
        add(method+"_apparent_PR_precision",[q for q in confirmed if q[method+"_review"]],"review","source-positive placement-PR")
        add(method+"_source_PR_capture_all_in_frame_requests",[q for q in episodes if q["primary"]],method+"_seen","first direct request")
        add(method+"_PR_capture_after_answered_request",[q for q in episodes if q["primary"] and q["calendar_complete"] and q["any14"] is True],method+"_seen","direct request")
        add(method+"_PR_capture_after_unanswered_request",[q for q in episodes if q["primary"] and q["calendar_complete"] and q["any14"] is False],method+"_seen","direct request")
    add("review_without_earlier_dated_direct_request",[q for q in pairs if q["review"] is True],"no_earlier","placement–first review")
    add("direct_request_any14",[q for q in episodes if q["primary"] and q["calendar_complete"]],"any14","first direct request")
    add("direct_request_no_observed_response",[q for q in episodes if q["primary"] and q["calendar_complete"]],"no_response","first direct request")
    full=[q for q in episodes if q["primary"] and q["calendar_complete"]]
    for assumed in (False,True):
        bounds=[{**q,"bound":assumed if q["any14"] is None else q["any14"]} for q in full]
        add("response_"+("upper" if assumed else "lower")+"_missing_outcome_bound",bounds,"bound","first direct request")
    for offer,action in [(True,True),(True,False),(False,True),(False,False)]:
        known=[{**q,"in_cell":q["formal"]==offer and q["review"]==action} for q in pairs if q["formal"] is not None and q["review"] is not None]
        add("same_window_direct_"+str(int(offer))+"_review_"+str(int(action)),known,"in_cell","classifiable placement-PR")
    for name,field in [("team_request_present","team"),("self_requests_present","self_request")]:
        add(name,[q for q in pairs if q["timeline_ok"]],field,"placement-PR")
    for name in ["active_response","withdrawn","closed_or_merged","expired_without_visible_response","right_censored","indeterminate"]:
        g=[{**q,"event":q["active_outcome"]==name} for q in episodes if q["primary"]];add("first_competing_"+name,g,"event","first direct request")
    return pd.DataFrame(rows)
def run(directory,out,original_indexes=None):
    ix,threads=old_index() if original_indexes is None else original_indexes
    key=(directory/"projection-key").read_bytes()
    pairs=[];eps=[];acts=[];losses=defaultdict(int);completeness={}
    enrolled={};plan=json.loads((directory/"frame-plan.json").read_text())
    for code,specification in plan.items():
        m=directory/code/"enumeration.json"
        for s in specification["placements"]:
            pk=s["project_key"];enrolled[pk]=s;completeness.setdefault(pk,True)
            if not s.get("verified_id") or not s.get("identity_evidence"):completeness[pk]=False
        if not m.exists() or not json.loads(m.read_text()).get("complete"):
            for s in specification["placements"]:completeness[s["project_key"]]=False
            losses["incomplete_frame"]+=1;continue
        manifest=json.loads(m.read_text())
        spec=manifest["spec"];start=dt(spec["window_start"]);end=dt(spec["window_end"]);repo=spec["repo"].lower()
        for subject in spec["placements"]:
            # Bind numeric GitHub ID to the roster by verified, authorized evidence supplied offline.
            if not subject.get("verified_id") or not subject.get("identity_evidence"):losses["unverified_subject"]+=1;continue
            subj=digest(key,"account",subject["verified_id"]);pk=subject["project_key"];org=subject["site"]
            weight=1/float(subject["selection_probability"]);completeness.setdefault(pk,True)
            for pr in manifest["prs"]:
                n=pr["number"];path=m.parent/(str(n)+".json")
                if not path.exists():losses["missing_bundle"]+=1;completeness[pk]=False;continue
                b=json.loads(path.read_text());res=assess(b,subj,start,end,dt(b["fetched_at"]))
                if res["eligibility"]!="eligible":
                    losses[res["eligibility"]]+=1
                    if res["eligibility"].startswith("unknown"):completeness[pk]=False
                    continue
                frame_key=(start.year,repo,n);historical=ix.get(frame_key);ai=set();bi=set();all_ai=set();all_bi=set()
                seen_sources=threads.get(frame_key,set());a_seen=pk in seen_sources;b_seen=bool(seen_sources)
                if historical is not None:
                    mine=historical.project_key.eq(pk);a_seen=a_seen or bool(mine.any());b_seen=True
                    known_logins={str(x).strip().lower() for x in subject["verified_logins"]}
                    ext=historical[historical.login.isin(known_logins)&historical.source_type.isin(["pull_request_review","review_comment"])]
                    all_bi=set(zip(ext.source_type,ext.message_id.astype(str)))
                    mine_ext=ext[ext.project_key.eq(pk)];all_ai=set(zip(mine_ext.source_type,mine_ext.message_id.astype(str)))
                    g=ext[ext.ts.ge(start)&ext.ts.lt(end)]
                    bi=set(zip(g.source_type,g.message_id.astype(str)))
                    p=g[g.project_key.eq(pk)];ai=set(zip(p.source_type,p.message_id.astype(str)))
                c=res["action_ids"];ok=res["complete_action_history"]
                if not ok:completeness[pk]=False
                common=dict(place=pk,org=org,repo=repo,stratum=subject["sampling_stratum"],weight=weight,A_seen=a_seen,B_seen=b_seen,reference_pages_ok=ok)
                pairs.append(dict(**common,A_review=bool(ai),B_review=bool(bi),review=res["review"],formal=res["formal"],team=res["team_seen"],
                                  self_request=bool(res["self_requests"]),timeline_ok=b["status"].get("timeline")=="ok",
                                  no_earlier=(not res["earlier_formal"]) if res["earlier_formal"] is not None else None))
                for eid in c|ai|bi:acts.append(dict(**common,A=eid in ai,B=eid in bi,C=eid in c,A_physical=eid in all_ai,
                                                     B_physical=eid in all_bi,action_pages_ok=ok))
                for e in res["episodes"]:
                    eps.append(dict(**common,**e,no_response=None if e["any14"] is None else not e["any14"]))
    # Only release cross-site aggregated estimates, never local keys or event records.
    out.mkdir(parents=True,exist_ok=True);summary=summarize(pairs,eps,acts)
    totals=[]
    for name in ["A","B"]:
        g=[]
        for pk,subject in enrolled.items():
            q=[x for x in pairs if x['place']==pk]
            if not completeness.get(pk) or any(x[name+'_review'] for x in q):continue
            g.append(dict(org=subject['site'],stratum=subject['sampling_stratum'],weight=1/float(subject['selection_probability']),recovered=any(x['review'] is True for x in q)))
        totals.append(dict(metric=name+"_positive_placement_among_apparent_negatives_in_complete_frames",unit="placement",**measure(g,"recovered")))
    dispersion=[]
    for level in ('org','repo'):
        d=pd.DataFrame([q for q in acts if q['C'] and q['action_pages_ok']]);
        if not d.empty:
            for method in ('A','B'):
                d['miss']=1-d[method].astype(int);rates=d.groupby(level).miss.agg(['mean','size']);rates=rates[rates['size']>=5]
                dispersion.append(dict(level=level,method=method,min_events=5,groups=len(rates),q25=rates['mean'].quantile(.25),median=rates['mean'].median(),q75=rates['mean'].quantile(.75)))
    pd.DataFrame(dispersion,columns=['level','method','min_events','groups','q25','median','q75']).to_csv(out/'reference-dispersion.csv',index=False)
    pd.concat([summary,pd.DataFrame(totals)],ignore_index=True).to_csv(out/"reference-estimates.csv",index=False)
    (out/"reference-coverage.json").write_text(json.dumps(dict(eligible_pairs=len(pairs),request_episodes=len(eps),losses=dict(losses),
        pairs_with_unknown_formal=sum(x["formal"] is None for x in pairs),pairs_with_unknown_review=sum(x["review"] is None for x in pairs)),indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("private_cache",type=Path);p.add_argument("output",type=Path);a=p.parse_args();run(a.private_cache,a.output)
