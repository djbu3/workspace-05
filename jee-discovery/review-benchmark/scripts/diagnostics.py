"""Unlabeled paired prediction diagnostics. No prediction is treated as a human judgment."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from analysis import ROOT,ratio
from suggestions import parse
from rules import APPROVAL
from analysis import org_interval
def summarize(directory):
    rows=[];subsets={}
    for label in ["pilot","evaluation"]:
        key=pd.read_csv(directory/(label+"-key.csv"),dtype={"case":str})
        p=pd.read_csv(directory/(label+"-predictions.csv"),dtype={"case":str})
        inputs=pd.DataFrame(json.loads((directory/(label+"-inputs.json")).read_text()))
        q=key.merge(p,on="case",validate="one_to_one").merge(inputs[["case","target"]],on="case",validate="one_to_one")
        assert len(q)==len(key)==len(p)
        subsets[label]=set(q.pr)
        flags=q.target.map(parse)
        groups={"all":np.ones(len(q),bool),"terse_clean":q.terse.to_numpy(bool),"surface_assent":q.target.map(lambda t:bool(APPROVAL.fullmatch(t))).to_numpy(),
                "inline_suggestion":(q.channel.eq("inline")&flags.map(lambda x:x[1])).to_numpy(),
                "standalone_inline_suggestion":(q.channel.eq("inline")&flags.map(lambda x:x[2])).to_numpy()}
        for group,g in groups.items():
            for name,values,include in [
                    ("six_family",q.m1,np.ones(len(q),bool)),("expanded_union",np.maximum(q.m1,q.m2),np.ones(len(q),bool)),
                    ("text_positive",q.text>=.5,np.ones(len(q),bool)),("context_positive",q.context>=.5,np.ones(len(q),bool)),
                    ("text_negative_context_positive",(q.text<.5)&(q.context>=.5),np.ones(len(q),bool)),
                    ("text_positive_context_negative",(q.text>=.5)&(q.context<.5),np.ones(len(q),bool)),
                    ("real_context_changes_call",(q.text>=.5)!=(q.context>=.5),np.ones(len(q),bool)),
                    ("unrelated_context_changes_call",(q.text>=.5)!=(q.shuffled>=.5),q.swap_available),
                    ("real_vs_unrelated_disagree",(q.context>=.5)!=(q.shuffled>=.5),q.swap_available),
                    ("commit_only_changes_call",(q.text>=.5)!=(q.commit>=.5),np.ones(len(q),bool))]:
                den=g&include;num=den&np.asarray(values,bool);pt,lo,hi=ratio(key,num,den)
                rows.append(dict(frame=label,group=group,indicator=name,count=int(num.sum()),observed_denominator=int(den.sum()),
                                 weighted_rate=pt,finite_design_lo=lo,finite_design_hi=hi))
        real_flip=((q.text>=.5)!=(q.context>=.5)).to_numpy()
        wrong_flip=((q.text>=.5)!=(q.shuffled>=.5)).to_numpy()
        common=q.swap_available.to_numpy(bool);contrast=common*(real_flip.astype(int)-wrong_flip.astype(int))
        pt,lo,hi=ratio(key,contrast,common,(-1,1));ol,oh=org_interval(key,contrast,common)
        rows.append(dict(frame=label,group="matched_donor_available",indicator="real_minus_unrelated_flip_fraction",
                         count=int(contrast.sum()),observed_denominator=int(common.sum()),weighted_rate=pt,finite_design_lo=lo,finite_design_hi=hi,
                         real_flips=int((common&real_flip).sum()),unrelated_flips=int((common&wrong_flip).sum()),
                         organization_sensitivity_lo=ol,organization_sensitivity_hi=oh))
    pd.DataFrame(rows).to_csv(ROOT/"tables/unlabeled-comparisons.csv",index=False)
    syn=pd.read_csv(ROOT/"tables/synthetic-model-check.csv")
    known=syn.intended.isin(["yes","no"]);s=syn[known];y=s.intended.eq("yes")
    metrics=[]
    for name in ["text","context"]:
        metrics.append(dict(arm=name,authored_controls=len(syn),with_definite_intended_response=len(s),
            threshold_matches=int(((s[name]>=.5)==y).sum()),expected_positives=int(y.sum()),expected_negatives=int((~y).sum()),
            brier_against_authored_intent=float(((s[name]-y.astype(int))**2).mean())))
    pd.DataFrame(metrics).to_csv(ROOT/"tables/synthetic-summary.csv",index=False)
def placement_evidence():
    # Exploratory overlap in observable expression types, prompted by the structural audit.
    from archive import frame
    f=frame()
    f["replacement"]=f.channel.eq("inline")&f.body.map(lambda s:parse(s)[1])
    by=f.groupby(["project_key","org"]).agg(six=("m1","any"),suggest=("replacement","any")).reset_index()
    rows=[]
    for label,value in [("six-family-positive",by.six),("structured-proposal-present",by.suggest),
                        ("both",by.six&by.suggest),("proposal-without-any-six-family-hit",by.suggest&~by.six),
                        ("either-kind-of-evidence",by.suggest|by.six)]:
        base=by.assign(pi=1.);selected=value.to_numpy();den=np.ones(len(by),bool)
        lo,hi=org_interval(base,selected,den)
        rows.append(dict(evidence=label,placements=int(value.sum()),outgoing_placements=len(by),sites_with_evidence=by.loc[value,"org"].nunique(),
                         finite_rate=value.mean(),organization_sensitivity_lo=lo,organization_sensitivity_hi=hi))
    pd.DataFrame(rows).to_csv(ROOT/"tables/placement-expression.csv",index=False)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("private",type=Path);p.add_argument("--placements",action="store_true")
    a=p.parse_args();summarize(a.private)
    if a.placements:placement_evidence()
