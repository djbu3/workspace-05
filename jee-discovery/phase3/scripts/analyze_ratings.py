"""Analyze genuinely completed ratings on the stratified finite frame. No blank label is imputed."""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from design import SEED
DIMS=["social","coordination","clarification","diagnosis","criterion","justification","actionable","alternative"]
SCALES={**{k:["0","1","2","U"] for k in DIMS},"correctness":["correct","partly","incorrect","indeterminate","not_applicable"],
        "context":["adequate","partial","insufficient","empty_approval"]}
def score(row):
    if not row["context"] or row["context"] in {"insufficient","empty_approval"}:return np.nan
    if row["diagnosis"]=="" or row["criterion"]=="":return np.nan
    if row["correctness"] in {"partly","indeterminate",""}:return np.nan
    relevant="2" in [row["diagnosis"],row["criterion"]]
    if relevant:
        if row["correctness"]=="correct":return 1.
        if row["correctness"]=="incorrect":return 0.
        return np.nan
    if "U" in [row["diagnosis"],row["criterion"]]:return np.nan
    return 0.
def read(path,key):
    d=pd.read_csv(path,dtype=str,keep_default_na=False)
    if len(d)!=len(key) or d.case.duplicated().any() or set(d.case)!=set(key.case):raise ValueError("Rater key mismatch")
    for k,levels in SCALES.items():
        if not d[k].isin([""]+levels).all():raise ValueError("Unrecognized rating in "+k)
    d["sound"]=d.apply(score,axis=1)
    return d
def ratio(d,y,x):
    """Taylor linearization for ratio of stratified SRS totals, with finite-population correction."""
    weights=1/d.pi;y=np.asarray(y,float);x=np.asarray(x,float)
    den=(weights*x).sum()
    if not den:return [None,None,None]
    estimate=(weights*y).sum()/den
    tmp=d.assign(res=y-estimate*x)
    var=0.
    for h,q in tmp.groupby("stratum"):
        n=len(q);N=q.N.iloc[0]
        if n==1 and N>1:return [estimate,None,None]
        if n>1:var+=N**2*(1-n/N)*q.res.var(ddof=1)/n
    half=1.959964*max(0,var)**.5/den
    return [estimate,max(0,estimate-half),min(1,estimate+half)]
def estimates(d):
    rows=[];S=d.stratum.eq("positive");valid=d.sound.notna();y=d.sound.eq(1);n=d.sound.eq(0);u=~valid
    def add(k,a,b):
        pt,lo,hi=ratio(d,a,b);rows.append(dict(interp=k,sample_numerator=int(a.sum()),sample_denominator=int(b.sum()),weighted_estimate=pt,lo=lo,hi=hi))
    for g,k in [(pd.Series(True,index=d.index),"all"),(S,"screen_positive"),(~S,"screen_negative")]:
        add(k+"_judgment_among_assessable",g&y,g&valid)
        add(k+"_judgment_lower_bound",g&y,g)
        add(k+"_judgment_upper_bound",g&(y|u),g)
        add(k+"_indeterminate",g&u,g)
    add("screen_sensitivity_among_assessable",S&y,y);add("screen_specificity_among_assessable",~S&n,n)
    add("screen_sensitivity_lower_bound",S&y,y|(~S&u));add("screen_sensitivity_upper_bound",S&(y|u),y|(S&u))
    if "correctness" in d:
        for dimension in ("correctness","context"):
            for level in SCALES[dimension]:
                add(dimension+"_"+level,d[dimension].eq(level),d[dimension].ne(""))
        specific=d.diagnosis.eq("2")|d.criterion.eq("2")
        add("incorrect_specific_appraisal",specific&d.correctness.eq("incorrect"),d.context.ne(""))
        add("judgment_among_adequate_context",y&d.context.eq("adequate"),valid&d.context.eq("adequate"))
    return pd.DataFrame(rows)
def compare(d1,d2,key):
    """Nominal kappa incl. U. Ordinal weighted kappa excludes U and reports its separate agreement."""
    rows=[]
    for dim,levels in SCALES.items():
        q=key[["case","pi","org"]].merge(d1[["case",dim]],on="case").merge(d2[["case",dim]],on="case",suffixes=("_a","_b"))
        a,b=dim+"_a",dim+"_b";q=q[q[a].ne("")&q[b].ne("")]
        for typ in (["nominal","ordinal"] if dim in DIMS else ["nominal"]):
            use=levels if typ=="nominal" else ["0","1","2"]
            p=q[q[a].isin(use)&q[b].isin(use)]
            if p.empty:continue
            orgs=list(p.org.unique());m=len(use);maps={l:i for i,l in enumerate(use)}
            cubes=np.zeros((len(orgs),m,m))
            for ri in p.itertuples(index=False,name=None):
                _,prob,org,ra,rb=ri;cubes[orgs.index(org),maps[ra],maps[rb]]+=1/prob
            dist=np.ones((m,m))-np.eye(m) if typ=="nominal" else np.abs(np.arange(m)[:,None]-np.arange(m)[None,:])/(m-1)
            def summ(tab):
                tab=tab/tab.sum();expected=np.outer(tab.sum(axis=1),tab.sum(axis=0));den=(expected*dist).sum()
                return (np.trace(tab),1-(tab*dist).sum()/den if den>0 else np.nan)
            agree,kappa=summ(cubes.sum(axis=0));lo=hi=None
            if len(orgs)>1:
                rng=np.random.default_rng(SEED);ks=[summ(cubes[ix].sum(axis=0))[1] for ix in rng.integers(len(orgs),size=(1000,len(orgs)))]
                if np.isfinite(ks).any():lo,hi=np.nanquantile(ks,[.025,.975])
            pos=neg=None
            if typ=='ordinal':
                tab=cubes.sum(axis=0);aa=tab[1:,1:].sum();dd=tab[0,0];dis=tab[0,1:].sum()+tab[1:,0].sum()
                pos=2*aa/(2*aa+dis) if 2*aa+dis else None;neg=2*dd/(2*dd+dis) if 2*dd+dis else None
            rows.append(dict(dimension=dim,agreement_type=typ,paired_ratings=len(p),sites=len(orgs),weighted_exact_agreement=agree,kappa=kappa,kappa_lo=lo,kappa_hi=hi,positive_agreement=pos,negative_agreement=neg))
    return pd.DataFrame(rows)
def main():
    a=argparse.ArgumentParser();a.add_argument("key",type=Path);a.add_argument("rater1",type=Path);a.add_argument("rater2",type=Path)
    a.add_argument("out",type=Path);a.add_argument("--adjudicated",type=Path);v=a.parse_args()
    key=pd.read_csv(v.key,dtype={"case":str});r1=read(v.rater1,key);r2=read(v.rater2,key)
    if not r1.context.ne("").any() or not r2.context.ne("").any():print("No completed independent rating set. No validation estimates emitted.");return
    v.out.mkdir(parents=True,exist_ok=True);compare(r1,r2,key).to_csv(v.out/"human-agreement.csv",index=False)
    if v.adjudicated:
        d=key.merge(read(v.adjudicated,key)[["case","sound","correctness","context","diagnosis","criterion"]],on="case",validate="1:1")
        estimates(d).to_csv(v.out/"human-validity.csv",index=False)
if __name__=="__main__":main()
