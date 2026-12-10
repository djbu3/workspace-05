"""Pre-outcome site selection, precision calculations and frozen-source integrity."""
import csv,hashlib,json,math,os,secrets,sys
from pathlib import Path
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
OLD=ROOT.parent
SRC=OLD.parent/"workspace-02"
PRIVATE=OLD.parent/"jee-phase3-private"
TABLES=ROOT/"tables"
SEED=310812
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check_frozen():
    receipt=json.loads((ROOT/"protocol/freeze.json").read_text())
    assert sha(ROOT/"protocol/registered-design.md")==receipt["sha256"]
    f1=json.loads((OLD/"phase2/protocol/phase1-digests.json").read_text())
    for frame,d in [(OLD,f1),(OLD/"phase2",receipt["phase2_sha256"])]:
        for name,val in d.items():assert sha(frame/name)==val,str(frame/name)
    return len(f1),len(receipt["phase2_sha256"])
def private_csv(df,name):
    PRIVATE.mkdir(mode=0o700,exist_ok=True);os.chmod(PRIVATE,0o700)
    p=PRIVATE/name;tmp=p.with_suffix(".tmp")
    with os.fdopen(os.open(tmp,os.O_CREAT|os.O_TRUNC|os.O_WRONLY,0o600),"w") as f:df.to_csv(f,index=False)
    tmp.replace(p)
def write(name,rows):
    (rows if isinstance(rows,pd.DataFrame) else pd.DataFrame(rows)).to_csv(TABLES/(name+".csv"),index=False)
def roster():
    return pd.read_parquet(SRC/"data/census/source_v313_source_cohort.parquet",columns=["project_key","program_year","organization","mentee_login","organization_url","organization_projects_url"])
def draw():
    co=roster()
    # No outcome, repository discovered through activity, or post-placement field enters selection.
    sites=co.groupby(["program_year","organization"],sort=True).size().rename("N").reset_index()
    sites["stratum"]=np.where(sites.N==1,"one","multiple")
    rng=np.random.default_rng(SEED);sites["priority"]=rng.random(len(sites))
    sites=sites.sort_values(["program_year","stratum","priority"])
    sites["order"]=sites.groupby(["program_year","stratum"]).cumcount()+1
    sites["stratum_N"]=sites.groupby(["program_year","stratum"]).N.transform("size")
    private_csv(sites,"site-order.csv")
    pieces=[];out=[]
    for (year,stratum),grp in sites.groupby(["program_year","stratum"]):
        first=grp.iloc[0];p=co[(co.program_year==year)&(co.organization==first.organization)].sort_values("project_key").copy()
        p=p.iloc[rng.permutation(len(p))[:3]].copy()
        p["site_probability"]=1/len(grp);p["within_site_probability"]=min(3,len(co[(co.program_year==year)&(co.organization==first.organization)]))/int(first.N)
        p["selection_probability"]=p.site_probability*p.within_site_probability
        pieces.append(p)
        out.append(dict(year=year,roster_stratum=stratum,eligible_site_years=len(grp),eligible_placements=int(grp.N.sum()),pilot_site_years=1,pilot_placements=len(p)))
    sample=pd.concat(pieces,ignore_index=True)
    private_csv(sample,"pilot-placement-key.csv")
    write("sample-frame",out)
    summary=dict(roster_placements=len(co),organizations=co.organization.nunique(),site_years=len(sites),selected_site_years=6,
        selected_organizations=sample.organization.nunique(),selected_placements=len(sample),selected_accounts=sample.mentee_login.nunique(),
        contains_preplacement_dated_repo_attestation=False)
    (TABLES/"sample-draw.json").write_text(json.dumps(summary,indent=2)+"\n")
def precision():
    z=1.959963984540054;rows=[]
    for icc_person,icc_site in [(0.,0.),(.15,.04),(.3,.1)]:
        for m,k in [(4,3),(4,1),(8,3)]:
            D=1+(m-1)*icc_person+m*(k-1)*icc_site
            for target,h,share in [("response_fraction",.08,None),("capture_risk_difference",.10,.5),("capture_risk_difference",.10,.25)]:
                v=.25 if share is None else .25/share+.25/(1-share)
                eff=math.ceil(z*z*v/(h*h))
                n=math.ceil(z*z*v*D/(h*h*.9))
                people=max(80,math.ceil(n/m));sites=max(30,math.ceil(people/k))
                rows.append(dict(target=target,half_width=h,answered_share=share,mean_units_person=m,mean_people_site=k,icc_person=icc_person,
                                 icc_site=icc_site,design_effect=D,effective_independent_needed=eff,planned_invites=n,expected_complete_fraction=.90,people_floor=people,site_floor=sites))
    write("invitation-precision",rows)
    vals=[]
    for deff in [1,1.5,2]:
        for evaluable in [.8,.9,1.]:
            N=3297;h=.06
            req=z*z*.25*deff/(h*h);scorable=math.ceil(N*req/(N-1+req))
            vals.append(dict(frame="lexical_negative",population=N,half_width=h,design_effect=deff,evaluable=evaluable,
                             required_scorable=scorable,draw=min(N,math.ceil(scorable/evaluable)),positive_census=50))
    write("annotation-precision",vals)
if __name__=="__main__":
    print("Verified frozen original files:",check_frozen());draw();precision()
