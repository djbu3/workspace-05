"""Compute real pilot agreement or paired benchmark validity. Blank ratings cannot produce an estimate."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
LEVELS={"detection":{"yes","no","U"},"adequacy":{"sufficient","partial","insufficient"},
        "support":{"target","discussion","description","snippet","commit","none","unclear"},
        "correctness":{"correct","partly","incorrect","U","NA"}}
def load_ratings(path,key):
    d=pd.read_csv(path,dtype=str,keep_default_na=False)
    if d.case.duplicated().any() or set(d.case)!=set(key.case):raise ValueError("Rating cases differ from the assignment")
    for k,levels in LEVELS.items():
        if not d[k].isin(levels|{""}).all():raise ValueError("Invalid code in "+k)
    complete=d.detection.ne("")
    if (complete & d[list(LEVELS)].eq("").any(axis=1)).any():raise ValueError("Complete each dimension for scored actions")
    seconds=pd.to_numeric(d.seconds.replace("",np.nan),errors="raise")
    if (seconds.dropna()<=0).any():raise ValueError("Active rating time must be positive")
    d["seconds"]=seconds
    return d.set_index("case").loc[key.case].reset_index()
def ratio(key,numerator,denominator,limits=(0,1)):
    # Domain/ratio estimator in the actual stratified SRS design, with finite population correction.
    y=np.asarray(numerator,dtype=float);x=np.asarray(denominator,dtype=float)
    wt=1/key.pi.to_numpy();den=wt@x
    if den<=0:return (np.nan,np.nan,np.nan)
    theta=wt@y/den;variance=0.
    calc=key.assign(residual=y-theta*x)
    for _,cell in calc.groupby("stratum"):
        N=int(cell.N.iloc[0]);n=len(cell)
        if n!=int(cell.n.iloc[0]) or not np.allclose(cell.pi,n/N):raise ValueError("Incomplete design stratum")
        if n==N:continue
        if n<2:return theta,np.nan,np.nan
        variance+=N*N*(1-n/N)*cell.residual.var(ddof=1)/n
    margin=1.95996398454*np.sqrt(variance)/den
    return float(theta),float(max(limits[0],theta-margin)),float(min(limits[1],theta+margin))
def org_interval(key,num,den):
    q=key.assign(num=np.asarray(num)/key.pi,den=np.asarray(den)/key.pi).groupby("org")[["num","den"]].sum().to_numpy()
    if len(q)<2:return np.nan,np.nan
    rng=np.random.default_rng(328497);b=q[rng.integers(len(q),size=(2000,len(q)))].sum(axis=1);b=b[b[:,1]>0]
    return tuple(np.quantile(b[:,0]/b[:,1],[.025,.975])) if len(b) else (np.nan,np.nan)
def report(rows,key,name,num,den,limits=(0,1)):
    est,lo,hi=ratio(key,num,den,limits)
    ol,oh=org_interval(key,num,den)
    rows.append(dict(metric=name,denominator=int(np.sum(den)),numerator_or_sum=float(np.sum(num)),estimate=est,design_lo=lo,design_hi=hi,
                     organization_sensitivity_lo=ol,organization_sensitivity_hi=oh))
def prevalence(rows,key,labels,prefix):
    known=labels.isin(["yes","no"]);yes=labels.eq("yes");one=np.ones(len(key),bool)
    report(rows,key,prefix+"_among_assessable",yes,known)
    report(rows,key,prefix+"_full_lower",yes,one)
    report(rows,key,prefix+"_full_upper",yes|~known,one)
def categorical_agreement(key,a,b):
    levels=["no","yes","U"]
    weights=1/key.pi.to_numpy();complete=a.isin(levels)&b.isin(levels)
    matrices=[]
    for _,ix in key[complete].groupby("org").groups.items():
        tab=np.zeros((3,3))
        for i in ix:tab[levels.index(a.iloc[i]),levels.index(b.iloc[i])]+=weights[i]
        matrices.append(tab)
    if not matrices:return np.nan,np.nan,np.nan
    def kappa(t):
        t=t/t.sum();expected=t.sum(axis=0)@t.sum(axis=1)
        return (np.trace(t)-expected)/(1-expected) if expected<1 else np.nan
    m=np.asarray(matrices);point=kappa(m.sum(axis=0));lo=hi=np.nan
    if len(m)>1:
        rng=np.random.default_rng(328497)
        sims=[kappa(m[i].sum(axis=0)) for i in rng.integers(len(m),size=(1000,len(m)))]
        if np.isfinite(sims).any():lo,hi=np.nanquantile(sims,[.025,.975])
    return point,lo,hi
def pilot(key,a,b,criterion=None):
    rows=[];one=np.ones(len(key),bool)
    for label,d in [("reader1",a),("reader2",b)]:
        prevalence(rows,key,d.detection,label+"_evaluation")
        times=d.loc[d.detection.ne(""),"seconds"].dropna()
        for stat,value in [("median",times.median()),("p25",times.quantile(.25)),("p75",times.quantile(.75))]:
            rows.append(dict(metric=label+"_active_seconds_"+stat,denominator=len(times),estimate=value))
    known=a.detection.isin(["yes","no"])&b.detection.isin(["yes","no"])
    complete=a.detection.ne("")&b.detection.ne("")
    same=a.detection.eq(b.detection);pos=a.detection.eq("yes")&b.detection.eq("yes");neg=a.detection.eq("no")&b.detection.eq("no")
    kappa,lo,hi=categorical_agreement(key,a.detection,b.detection)
    rows.append(dict(metric="three_category_weighted_cohen_kappa",denominator=int(complete.sum()),estimate=kappa,
                     organization_sensitivity_lo=lo,organization_sensitivity_hi=hi))
    report(rows,key,"both_assessable",known,one);report(rows,key,"three_category_agreement",same&complete,complete)
    report(rows,key,"binary_agreement",known&same,known)
    disagreements=(known&~same).astype(int)
    for label,k in [("positive",pos),("negative",neg)]:
        num=2*k.astype(int);den=num+disagreements
        est,lo,hi=ratio(key,num,den)
        rows.append(dict(metric=label+"_agreement",denominator=int(known.sum()),numerator_or_sum=int(k.sum()),estimate=est,design_lo=lo,design_hi=hi))
    supported={"discussion","description","snippet","commit"}
    outside=pos&a.support.isin(supported)&b.support.isin(supported)
    report(rows,key,"both_positive_and_both_require_surrounding_evidence",outside,one)
    for dim in ["adequacy","support","correctness"]:
        both=a[dim].ne("")&b[dim].ne("")
        report(rows,key,dim+"_agreement",both&a[dim].eq(b[dim]),both)
    time_ok=all(d.loc[d.detection.ne(""),"seconds"].notna().all() and d.seconds.median()<=480 for d in [a,b])
    flow=dict(assigned=len(key),paired_completed=int(complete.sum()),both_assessable=int(known.sum()),
        binary_agree=int((known&same).sum()),both_yes=int(pos.sum()),both_no=int(neg.sum()),both_need_surrounding=int(outside.sum()),
        first_missing_time=int((a.detection.ne("")&a.seconds.isna()).sum()),second_missing_time=int((b.detection.ne("")&b.seconds.isna()).sum()))
    flow["pilot_spending_gate_pass"]=bool(len(key)==24 and complete.all() and known.sum()>=18 and (known&same).sum()>=.8*known.sum() and pos.sum()>=3 and neg.sum()>=3 and outside.sum()>=4 and time_ok)
    if criterion is not None:prevalence(rows,key,criterion.detection,"adjudicated_evaluation")
    return pd.DataFrame(rows),flow
def benchmark(key,pred,criterion):
    pred=pred.set_index("case").loc[key.case].reset_index()
    p=pd.DataFrame({"m1":pred.m1,"m2":np.maximum(pred.m1,pred.m2),"text":pred.text,"context":pred.context,
                    "shuffled":pred.shuffled,"commit":pred.commit})
    if p[["m1","m2","text","context","commit"]].isna().any().any() or ((p<0)|(p>1)).any().any():raise ValueError("Invalid or missing primary predictions")
    known=criterion.detection.isin(["yes","no"]).to_numpy();y=criterion.detection.eq("yes").astype(int).to_numpy()
    rows=[];prevalence(rows,key,criterion.detection,"criterion")
    for name in p:
        valid=known&p[name].notna().to_numpy();guess=p[name].fillna(0).to_numpy()
        report(rows,key,name+"_sensitivity",valid&(y==1)&(guess>=.5),valid&(y==1))
        report(rows,key,name+"_specificity",valid&(y==0)&(guess<.5),valid&(y==0))
        report(rows,key,name+"_brier",valid*(guess-y)**2,valid)
    for field,selected,arm,other in [
        ("primary",np.ones(len(key),bool),"text","context"),("very_short",key.terse.astype(bool).to_numpy(),"text","context"),
        ("conditional_shuffled",pred.swap_available.to_numpy(bool),"shuffled","context"),
        ("text_vs_shuffled",pred.swap_available.to_numpy(bool),"text","shuffled"),
        ("commit_only",np.ones(len(key),bool),"text","commit")]:
        valid=selected&known
        l=p[arm].fillna(0).to_numpy();r=p[other].fillna(0).to_numpy()
        d0=l*l-r*r;d1=(l-1)**2-(r-1)**2;obs=np.where(y==1,d1,d0)
        report(rows,key,field+"_paired_brier_improvement",valid*obs,valid,(-1,1))
        for limit,merge in [("lower",np.minimum),("upper",np.maximum)]:
            bound=np.where(known,obs,merge(d0,d1))
            report(rows,key,field+"_unknown_"+limit,selected*bound,selected,(-1,1))
    return pd.DataFrame(rows)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("mode",choices=["pilot","benchmark"])
    p.add_argument("key",type=Path);p.add_argument("a",type=Path);p.add_argument("b",type=Path);p.add_argument("output",type=Path)
    p.add_argument("--criterion",type=Path);p.add_argument("--predictions",type=Path);args=p.parse_args()
    if args.a.resolve()==args.b.resolve():raise ValueError("Provide two independently completed rating files")
    key=pd.read_csv(args.key,dtype={"case":str}).sort_values("case").reset_index(drop=True)
    a=load_ratings(args.a,key);b=load_ratings(args.b,key)
    if not a.detection.ne("").any() or not b.detection.ne("").any():
        print("No pair of completed independent rating sets. No human estimate generated.");return
    if args.output.resolve().is_relative_to(ROOT.parent):raise ValueError("Review resulting aggregates in private storage first")
    args.output.mkdir(mode=0o700,parents=True,exist_ok=True)
    c=load_ratings(args.criterion,key) if args.criterion else None
    if args.mode=="pilot":
        if len(key)!=24:raise ValueError("Expected separate 24-case pilot key")
        stats,flow=pilot(key,a,b,c);stats.to_csv(args.output/"pilot-estimates.csv",index=False)
        (args.output/"pilot-flow.json").write_text(json.dumps(flow,indent=2)+"\n")
    else:
        if len(key)!=497 or c is None or not args.predictions or not c.detection.ne("").all() or not (a.detection.ne("") & b.detection.ne("")).all():
            raise ValueError("The 497-case comparison requires locked paired ratings, predictions, and independent adjudication")
        pred=pd.read_csv(args.predictions,dtype={"case":str})
        if len(pred)!=len(key) or pred.case.duplicated().any() or set(pred.case)!=set(key.case):raise ValueError("Prediction-key mismatch")
        benchmark(key,pred,c).to_csv(args.output/"paired-validity.csv",index=False)
if __name__=="__main__":main()
