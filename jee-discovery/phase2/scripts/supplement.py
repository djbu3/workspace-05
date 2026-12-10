"""Supplementary token controls and recipient-independent discovery of invitation candidates."""
from collections import defaultdict
from bisect import bisect_left,bisect_right
import hashlib
import json
import re
import numpy as np
import pandas as pd
from common import ROOT,load,clean_text,csv,mean_ci,REVIEW,boot,verify_plan
from content_studies import prepare_review

STOP=set("""
a an the this that these those i we you they he she it they me us them it my our your their there here where when how 
and or but as at in on from to by of with for is are was were am be being been have has had s t can may might could would 
will should do did does done get gets got also so if then else than more less very only too some one all no yes not just 
which what who why about into out over up down my now new any each other most same such use using used maybe really 
please thanks thank looks good lgtm think need change changes code pr review file add added remove comment issue line like 
""".split())
def tokens(s):
    return frozenset(re.findall(r"[a-z][a-z0-9_]{2,}",re.sub(r"@[\w-]+"," ",s)))-STOP

def jaccard(x,y):
    return len(x&y)/len(x|y)

def language(rc,co):
    f=prepare_review(rc)
    f=f.loc[f.usable&(f.inc|f.out)].copy()
    f["tokens"]=f.clean.map(tokens)
    f=f[f.tokens.str.len()>=4].sort_values(["ts","message_id"])
    local={k:(g.sec.to_numpy(),list(g.itertuples())) for k,g in f[f.inc].groupby(["project_key","repo"])}
    others={k:(g.sec.to_numpy(),list(g.itertuples())) for k,g in f[f.inc].groupby(["year","repo","source_type"])}
    W=28*86400
    def nearest(group,e,back,condition):
        if group is None: return None
        times,rows=group
        if back:
            ix=range(bisect_left(times,e.sec)-1,bisect_left(times,e.sec-W)-1,-1)
        else:
            ix=range(bisect_right(times,e.sec),bisect_right(times,e.sec+W))
        return next((rows[i] for i in ix if rows[i].pr!=e.pr and rows[i].clean!=e.clean and condition(rows[i])),None)
    eligible=0;values=[]
    for e in f[f.out].itertuples():
        duration=(co.at[e.project_key,"end"]-co.at[e.project_key,"start"]).days
        if e.day<28 or e.day>=duration-28: continue
        eligible+=1
        g=local.get((e.project_key,e.repo))
        a=nearest(g,e,True,lambda _:True)
        b=nearest(g,e,False,lambda _:True)
        if a is None or b is None: continue
        s1=jaccard(e.tokens,a.tokens);s2=jaccard(e.tokens,b.tokens)
        c=nearest(others.get((e.year,e.repo,a.source_type)),e,True,
                  lambda v: v.focal!=e.focal and v.actor!=a.actor and v.pr!=a.pr and v.clean!=a.clean)
        s3=jaccard(e.tokens,c.tokens) if c is not None else np.nan
        values.append((e.project_key,e.org,s1,s2,s3,s1-s2,s1-s3))
    rows=[]
    d=pd.DataFrame(values,columns=["project","org","past","future","other_past","past_minus_future","own_minus_other"])
    for metric in d.columns[2:]:
        subset=d.dropna(subset=metric)
        pp=subset.groupby(["project","org"])[metric].mean().reset_index()
        rows.append(dict(metric=metric,eligible_outgoing=eligible,matched_outgoing=len(subset),**mean_ci(pp,metric)))
    csv("A-open-vocabulary",rows)

def invitation_union(co,raw,rc,pair,return_frames=False):
    mention=re.compile(r"(?<![\w-])@([a-z0-9][a-z0-9-]{0,38})(?![\w-])")
    prefix=r"(?:could|can|would|will)\s+you(?:\s+please)?\s+(?:re[- ]?)?review|please\s+(?:re[- ]?)?review|would\s+you\s+mind\s+reviewing"
    def addressed(s,u):
        return re.search(r"(?<![\w-])@"+u+r"(?![\w-])[^.!?@]{0,70}?(?:"+prefix+r")|(?:request(?:ing)? (?:a |an? code )?review from|for (?:a |code )?review by)\s*@"+u+r"(?![\w-])|(?:can|could|would)\s+@"+u+r"(?![\w-])\s+(?:please\s+)?review|(?:please review|could you review)[^.!?@]{0,48}@"+u+r"(?![\w-])",s) is not None
    links=pair.join(co[["focal","year"]],on="project_key").dropna(subset=["focal"])
    targets=links.groupby(["year","repo","focal"]).project_key.agg(list).to_dict()
    baseline=rc[rc["self"]&rc.pr.notna()].groupby(["year","repo","focal","pr"]).ts.min().to_dict()
    possible=rc[rc.pr.notna()&rc.owner.notna()&rc.actor.notna()&~rc.is_bot&rc.body.str.contains("@",regex=False,na=False)&rc.body.str.contains("review",case=False,regex=False,na=False)]
    saved=defaultdict(list)
    for e in possible.itertuples():
        s=clean_text(e.body)
        for u in set(mention.findall(s)):
            key=(e.year,e.repo,u)
            if key not in targets or u in (e.actor,e.owner) or not addressed(s,re.escape(u)):continue
            donor=e.focal!=u and baseline.get((e.year,e.repo,e.focal,e.pr),e.ts+pd.Timedelta(1))<=e.ts
            for p in targets[key]:
                if e.project_key==p: saved["personal"].append((p,u,e.pr,e.ts))
                if donor: saved["independent_donor"].append((p,u,e.pr,e.ts))
                if donor or p==e.project_key: saved["either"].append((p,u,e.pr,e.ts))
    earliest=raw.loc[raw.source_type.isin(REVIEW)&raw.pr.notna()&raw.actor.notna()].groupby(["actor","pr"]).ts.min().to_dict()
    personal=set((p,pr) for p,u,pr,t in saved["personal"])
    results=[];frames={}
    for frame in ("personal","independent_donor","either"):
        d=pd.DataFrame(saved[frame],columns=["project","focal","pr","ts"]).sort_values("ts").drop_duplicates(["project","pr"])
        d["first"]=pd.to_datetime([earliest.get((r.focal,r.pr),pd.NaT) for r in d.itertuples()],utc=True)
        eligible=d[(d["first"].isna()|d["first"].gt(d.ts))&(d.ts+pd.Timedelta(days=14)<d.project.map(co.end))].copy()
        eligible["yes"]=eligible["first"].le(eligible.ts+pd.Timedelta(days=14))
        eligible["org"]=eligible.project.map(co.org)
        if return_frames: frames[frame]=eligible.copy()
        eligible["in_personal"]=[(p,x) in personal for p,x in zip(eligible.project,eligible.pr)]
        for scope,q in [("all",eligible),("also_personal",eligible[eligible.in_personal]),("absent_from_personal",eligible[~eligible.in_personal])]:
            person=q.sort_values("ts").drop_duplicates(["focal","pr"])
            results.append(dict(frame=frame,scope=scope,candidates_before_time_rules=len(d),positive=int(q.yes.sum()),placements=q.project.nunique(),
                                accounts=q.focal.nunique(),unique_account_prs=len(person),unique_account_pr_positive=int(person.yes.sum()),**mean_ci(q,"yes")))
    if return_frames: return frames,saved
    csv("B-invitation-independent-capture",results)

if __name__=="__main__":
    verify_plan()
    assert hashlib.sha256((ROOT/"protocol/SUPPLEMENT.md").read_bytes()).hexdigest()==json.loads((ROOT/"protocol/supplement-freeze.json").read_text())["sha256"]
    c,r,f,p=load()
    language(f,c);invitation_union(c,r,f,p)

