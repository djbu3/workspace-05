"""A and D. Rule-based retrieval, temporal and environmental controls, paired change."""
from collections import defaultdict
from bisect import bisect_left,bisect_right
import numpy as np
import pandas as pd
from common import SPEC, REVIEW, table, csv, cues, mean_ci

def prepare_review(rc):
    cols=["project_key","repo","pr","actor","focal","owner","org","year","ts","day","message_id","source_type","body","inc","out","self","own_pr","strict","is_reviewer"]
    f=cues(rc.loc[rc.source_type.isin(REVIEW),cols]).reset_index(drop=True)
    f["sec"]=f.ts.astype("datetime64[s, UTC]").astype("int64")
    f["key"]=range(len(f))
    return f

def index_frame(f,keys):
    by={}
    for k,g in f.sort_values(["sec","message_id"]).groupby(keys):
        by[k]=(g.sec.to_numpy(),g.key.to_numpy())
    return by

def a_study(f,raw,co):
    numerics=f.fam.to_numpy(); clean=f.clean.to_numpy(); prs=f.pr.to_numpy()
    times=f.sec.to_numpy()
    lookup=f.set_index("key")
    summary=[];counts=[];pairs_main=None
    valid=f[f.usable & f.technical]
    # The prewindow check only marks prior observed use. It is not full lifetime prevalence.
    p=raw[raw.out & raw.day.between(-28,-1)]
    if len(p):
        rawtext=table("source_v320_interaction_messages",["project_key","thread_id","message_id","body"])
        p=p.merge(rawtext,on=["project_key","thread_id","message_id"],validate="m:1")
        p=cues(p)
        prior_pre=p[p.usable & p.technical]
    else:
        prior_pre=p.assign(fam=0)
    prev=defaultdict(list)
    for row in prior_pre.itertuples():
        prev[row.project_key].append((row.ts.value//10**9,int(row.fam)))
    for row in valid[valid.out].itertuples():
        prev[row.project_key].append((row.sec,int(row.fam)))
    for name,use in [("registered",valid),("without_global_template_filter",f[f.words.ge(4)&f.technical])]:
        incoming=use[use.inc]
        ix=index_frame(incoming,["project_key"]); local=index_frame(incoming,["project_key","repo"])
        pairs=[]; yield_rows=[]
        for e in use[use.out].itertuples():
            def window(reg,back):
                key=(e.project_key,e.repo) if reg else (e.project_key,)
                db=local if reg else ix
                if key not in db: return []
                t,ids=db[key]
                lo=bisect_left(t,e.sec-28*86400) if back else bisect_right(t,e.sec)
                hi=bisect_left(t,e.sec) if back else bisect_right(t,e.sec+28*86400)
                v=ids[lo:hi]
                if back: v=v[::-1]
                return [int(j) for j in v if prs[j]!=e.pr and clean[j]!=e.clean]
            bef=window(False,True); same=window(True,True); fut=window(True,False)
            anymatch=[j for j in bef if int(numerics[j])&int(e.fam)]
            samehit=[j for j in same if int(numerics[j])&int(e.fam)]
            # Placement-specific prior history first, then an account-environment control below.
            novel=any(not any(t<times[j] and mask & int(numerics[j]) & int(e.fam) for t,mask in prev[e.project_key]) for j in anymatch)
            has_time=e.day>=28
            ndays=(co.loc[e.project_key,"end"]-co.loc[e.project_key,"start"]).days
            yield_rows.append((e.project_key,e.org,e.pr,has_time,bool(bef),bool(anymatch),bool(samehit),
                                   any(lookup.at[j,"repo"]!=e.repo for j in anymatch),
                                   any(lookup.at[j,"actor"]!=e.owner for j in anymatch), bool(novel),
                                   bool(anymatch) and e.rationale,e.day))
            if e.day<28 or e.day>=ndays-28 or not same or not fut: continue
            j,k=same[0],fut[0]
            pairs.append((e.project_key,e.org,e.repo,e.year,e.key,j,k,int(e.fam),
                          int(bool(e.fam&int(numerics[j]))),int(bool(e.fam&int(numerics[k])))))
        y=pd.DataFrame(yield_rows,columns=["project","org","pr","full_prior","prior","match","same_repo","other_repo","different_counterpart","no_earlier_use","with_rationale","day"])
        for scope,yy in [("all",y),("full_28day_lookback",y[y.full_prior])]:
            for k in ["prior","match","same_repo","other_repo","different_counterpart","no_earlier_use","with_rationale"]:
                byp=yy.groupby(["project","org"])[k].mean().reset_index()
                counts.append(dict(rule=name,scope=scope,quantity=k,actions=int(yy[k].sum()),eligible_actions=len(yy),
                                positive_placements=yy.loc[yy[k],"project"].nunique(),**mean_ci(byp,k)))
        pp=pd.DataFrame(pairs,columns=["project","org","repo","year","e","before","after","fam","prior_hit","future_hit"])
        if pp.empty:
            summary.append(dict(rule=name,metric="matched_time_difference",actions=0,n=0))
            continue
        pp["difference"]=pp.prior_hit-pp.future_hit
        nf=len(SPEC["families"]);shift=((pp.fam.to_numpy()<<1)&((1<<nf)-1))|(pp.fam.to_numpy()>>(nf-1))
        pp["unrelated_hit"]=((shift&numerics[pp.before])>0).astype(int)
        pp["vs_unrelated"]=pp.prior_hit-pp.unrelated_hit
        for k in ["prior_hit","future_hit","difference","unrelated_hit","vs_unrelated"]:
            byp=pp.groupby(["project","org"])[k].mean().reset_index()
            summary.append(dict(rule=name,metric=k,actions=len(pp),**mean_ci(byp,k)))
        if name=="registered": pairs_main=(pp,incoming)
    csv("A-sequence-yield",counts)
    if pairs_main is not None:
        pp,incoming=pairs_main
        # Shuffle whole family sets across incoming records in this repo-year, without touching order.
        rng=np.random.default_rng(SPEC["seed"]); label=numerics.copy()
        strata=[g.key.to_numpy() for _,g in incoming.groupby(["repo","year"]) if len(g)>1]
        pos=pp.before.to_numpy(); fam=pp.fam.to_numpy()
        weights=1/pp.groupby("project").project.transform("size").to_numpy()/pp.project.nunique()
        obs=float(np.sum(((fam&label[pos])>0)*weights)); null=[]
        for _ in range(SPEC["permutations"]):
            for ids in strata: label[ids]=rng.permutation(numerics[ids])
            null.append(float(np.sum(((fam&label[pos])>0)*weights)))
        summary.append(dict(rule="registered",metric="repo_year_permutation_expectation",actions=len(pp),n=pp.project.nunique(),organizations=pp.org.nunique(),estimate=np.mean(null),lo=np.quantile(null,.025),hi=np.quantile(null,.975),observed_minus_null=obs-np.mean(null)))
    csv("A-balanced-controls",summary)
    return valid

def d_study(f):
    features=["technical","risk","rationale","alternative","action","criterion_rationale"]
    out=f[f.out & f.usable].sort_values(["ts","message_id"])
    first=out.drop_duplicates(["project_key","repo","source_type","pr"])
    rows=[]
    for _,g in first.groupby(["project_key","repo","source_type"],sort=False):
        if len(g)<2: continue
        a,b=g.iloc[0],g.iloc[-1]
        span=(b.ts-a.ts).total_seconds()/86400
        rows.append(dict(project=a.project_key,org=a.org,repo=a.repo,channel=a.source_type,span=span,
                    diffop=a.owner!=b.owner,length_match=(np.digitize(a.words,[16,41])==np.digitize(b.words,[16,41])),
                    **{"early_"+k:int(a[k]) for k in features},**{"late_"+k:int(b[k]) for k in features}))
    pairs=pd.DataFrame(rows)
    results=[]
    for name,mask in [("registered_7d",pairs.span>=7),("all_spans",pairs.span>=0),("14d",pairs.span>=14),
                      ("different_openers_7d",(pairs.span>=7)&pairs.diffop),("length_matched_7d",(pairs.span>=7)&pairs.length_match)]:
        pp=pairs[mask].sort_values(["span","repo","channel"],ascending=[False,True,True]).drop_duplicates("project").copy()
        for k in features:
            pp["diff"]=pp["late_"+k]-pp["early_"+k]
            results.append(dict(spec=name,proxy=k,early_positive=int(pp["early_"+k].sum()),late_positive=int(pp["late_"+k].sum()),gain=int(pp["diff"].eq(1).sum()),loss=int(pp["diff"].eq(-1).sum()),**mean_ci(pp,"diff")))
    csv("D-paired-text",results)

def e_study(f):
    focal=f[f["self"]]
    rows=[]
    for relation,g in [("all",focal),("own",focal[focal.own_pr]),("other",focal[focal.out])]:
        for name,mask in [("any",g.key.notna()),("archived_reviewer",g.is_reviewer),("usable_prose",g.usable),
                          ("technical_family",g.usable&g.technical),("family_and_rationale",g.usable&g.criterion_rationale)]:
            x=g[mask]
            rows.append(dict(relation=relation,indicator=name,actions=len(x),placements=x.project_key.nunique(),
                accounts=x.focal.nunique(),canonical_prs=x.pr.nunique(),base_placements=g.project_key.nunique()))
    csv("E-indicators",rows)
    rows=[]
    for name,pat in SPEC["families"].items():
        bit=1<<list(SPEC["families"]).index(name)
        for relation,g in [("incoming",f[f.inc]),("outgoing",f[f.out])]:
            x=g[g.usable&(g.fam.to_numpy()&bit).astype(bool)]
            rows.append(dict(family=name,relation=relation,actions=len(x),placements=x.project_key.nunique(),with_rationale=int(x.rationale.sum())))
    csv("A-family-coverage",rows)
