"""Design simulation and aggregate analysis for a future blinded educator experiment."""
import argparse
import math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import norm
from design import ROOT,SEED,write
def schedule(n,seed):
    if n%24:raise ValueError("Use balanced blocks of 24 raters")
    rng=np.random.default_rng(seed);people=rng.permutation(n);cases=rng.permutation(96)
    rows=[];per=n//6
    for b in range(6):
        panel=cases[16*b:16*b+16]
        for i,r in enumerate(people[b*per:(b+1)*per]):
            arms=(np.arange(16)+i)%4
            for order,j in enumerate(rng.permutation(16)):
                rows.append((int(r),int(panel[j]),int(arms[j]),order,b))
    d=pd.DataFrame(rows,columns=["educator","case","arm","order","panel"])
    assert not d.duplicated(["educator","case"]).any() and d.groupby(["educator","arm"]).size().eq(4).all()
    assert d.groupby(["case","arm"]).size().eq(n//24).all()
    return d
def plan():
    rng=np.random.default_rng(SEED+7);rows=[]
    for n in [48,96,144,192]:
        d=schedule(n,SEED+6);r=d.educator.to_numpy();c=d.case.to_numpy();a=d.arm.to_numpy()
        for attrition in [0,.10]:
            diff=[]
            for _ in range(1500):
                mean=.45+rng.normal(0,.08,n)[r]+rng.normal(0,.12,96)[c]
                slope=.10+rng.normal(0,.08,n)[r]+rng.normal(0,.10,32)[c%32]
                prob=np.clip(mean+slope*np.array([0,.25,.5,1])[a],.01,.99)
                y=rng.random(len(a))<prob;keep=(rng.random(n)>=attrition)[r]
                diff.append(y[keep&(a==3)].mean()-y[keep&(a==0)].mean())
            se=np.std(diff,ddof=1);avg=np.mean(diff);power=np.mean(np.abs(diff)>1.959964*se)
            rows.append(dict(educators=n,cases=96,site_blocks=32,ratings_planned=16*n,ratings_per_condition=4*n,
                educator_loss=attrition,replicates=len(diff),mean_marginal_difference=avg,empirical_sd=se,
                projected_half_width=1.959964*se,approx_detection_probability=power,simulation_mcse=np.sqrt(power*(1-power)/len(diff))))
    tab=pd.DataFrame(rows);write("educator-design-simulation",tab)
    choose=tab[(tab.educator_loss==.10)&(tab.approx_detection_probability>=.8)]
    chosen=int(choose.educators.min()) if len(choose) else int(tab.educators.max())
    sched=schedule(chosen,SEED+6);sched["arm"]=sched.arm.map(dict(enumerate("ABCD")))
    sched.to_csv(ROOT/"materials/educator-design-slots.csv",index=False)
def analyze(path,out):
    d=pd.read_csv(path,dtype={"educator":str,"case":str,"site":str})
    if d.duplicated(["case","educator"]).any():raise ValueError("Repeated exposure of one educator to a case")
    rows=[]
    for outcome in ["warranted","offers_more_practice","asks_for_information","unwarranted_negative"]:
        target=d[d.criterion_resolved.eq(1)] if outcome=="warranted" else d
        for first,last in [("A","D"),("A","B"),("B","C"),("C","D")]:
            all_rows=target[target.arm.isin([first,last])]
            q=all_rows.dropna(subset=[outcome]).copy()
            if q.arm.nunique()!=2:continue
            if not q[outcome].isin([0,1]).all():raise ValueError("Binary prespecified outcome required")
            y=q[outcome].to_numpy();b=q.arm.eq(last).to_numpy()
            def gap(w):
                w0=w[~b];w1=w[b]
                if not w0.sum() or not w1.sum():return np.nan
                return np.average(y[b],weights=w1)-np.average(y[~b],weights=w0)
            e,ename=pd.factorize(q.educator);s,sname=pd.factorize(q.site)
            rng=np.random.default_rng(SEED);sims=[]
            if len(ename)>=2 and len(sname)>=2:
                for _ in range(2000):
                    we=rng.multinomial(len(ename),np.full(len(ename),1/len(ename)))
                    ws=rng.multinomial(len(sname),np.full(len(sname),1/len(sname)))
                    sims.append(gap(we[e]*ws[s]))
            lo,hi=np.nanquantile(sims,[.025,.975]) if np.isfinite(sims).any() else (None,None)
            totals=all_rows.groupby("arm").size();answered=q.groupby("arm")[outcome].agg(["sum","size"])
            low=answered["sum"]/totals;high=(answered["sum"]+totals-answered["size"])/totals
            matched=q.groupby(["case","arm"])[outcome].mean().unstack().dropna()
            rows.append(dict(outcome=outcome,contrast=last+"-"+first,ratings=len(q),educators=len(ename),sites=len(sname),
                first_positive=int(answered.loc[first,"sum"]),first_observed=int(answered.loc[first,"size"]),first_assigned=int(totals[first]),
                last_positive=int(answered.loc[last,"sum"]),last_observed=int(answered.loc[last,"size"]),last_assigned=int(totals[last]),
                risk_difference=gap(np.ones(len(q))),lo=lo,hi=hi,missing_lower=low[last]-high[first],missing_upper=high[last]-low[first],
                paired_cases=len(matched),within_case_difference=(matched[last]-matched[first]).mean()))
    if not rows:print("No educator responses. No effect calculated.");return
    pd.DataFrame(rows).to_csv(out,index=False)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--ratings",type=Path);p.add_argument("--out",type=Path);a=p.parse_args()
    if a.ratings:analyze(a.ratings,a.out)
    else:plan()
