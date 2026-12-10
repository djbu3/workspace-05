"""Local data and aggregate-only statistics for phase 2."""
from pathlib import Path
import hashlib
import json
import re
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
OLD=ROOT.parent
SRC=OLD.parent/"workspace-02"
OUT=ROOT/"tables"
SPEC=json.loads((ROOT/"protocol/spec.json").read_text())
REVIEW=["pull_request_review","review_comment"]
BAD={"","ghost","deleted","[deleted]","unknown","nan","none","n/a","null"}

def table(name,cols=None,snapshot="census"):
    return pd.read_parquet(SRC/"data"/snapshot/(name+".parquet"),columns=cols)

def csv(name,records):
    df=records if isinstance(records,pd.DataFrame) else pd.DataFrame(records)
    df.to_csv(OUT/(name+".csv"),index=False)
    return df

def verify_plan():
    for name,h in json.loads((ROOT/"protocol/freeze.json").read_text())["sha256"].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==h, name

def norm(x):
    v=x.astype("string").str.strip().str.lower()
    return v.mask(v.isin(BAD))

def distinct_pr(frame):
    return norm(frame.repository)+"#"+frame.pr_number.astype("Int64").astype("string")

def boot(groups,stat):
    a=groups.to_numpy(dtype=float)
    original=np.asarray(stat(a.sum(axis=0)),float)
    if len(a)<2:
        return original,np.full_like(original,np.nan),np.full_like(original,np.nan)
    rng=np.random.default_rng(SPEC["seed"])
    tot=a[rng.integers(len(a),size=(SPEC["bootstrap"],len(a)))].sum(axis=1)
    with np.errstate(invalid="ignore",divide="ignore"):
        b=np.asarray([stat(x) for x in tot])
    low,high=np.nanquantile(b,[.025,.975],axis=0)
    return original,low,high

def mean_ci(frame,variable):
    a=frame[["org",variable]].dropna()
    if a.empty:
        return dict(n=0,organizations=0,estimate=None,lo=None,hi=None)
    grp=a.groupby("org")[variable].agg(["sum","count"])
    pt,lo,hi=boot(grp,lambda v:v[0]/v[1])
    return dict(n=len(a),organizations=len(grp),estimate=float(pt),lo=float(lo),hi=float(hi))

def load():
    co=table("source_v313_source_cohort",["project_key","mentee_login","organization","program_year","identity_source","identity_confidence"]).rename(columns={"organization":"org","program_year":"year"})
    co["focal"]=norm(co.mentee_login)
    co["artifact_id"]=co.identity_source.isin(["code_url_pull_request_author","code_url_issue_author","code_url_commit_author"])
    co=co.set_index("project_key",verify_integrity=True)
    fields=["project_key","repository","thread_id","pr_number","source_type","message_id","timestamp","author_id"]
    raw=table("source_v320_interaction_messages",fields).rename(columns={"timestamp":"ts"})
    rc=table("source_v320_messages_verified_roles",fields+["body","mentee_id","is_mentee","is_bot","is_reviewer","primary_program_start","primary_program_end","program_year"]).rename(columns={"timestamp":"ts"})
    cal=rc[["program_year","primary_program_start","primary_program_end"]].drop_duplicates().set_index("program_year",verify_integrity=True)
    co["start"]=co.year.map(cal.primary_program_start)
    co["end"]=co.year.map(cal.primary_program_end)
    for f in [raw,rc]:
        f["repo"]=norm(f.repository)
        f["pr"]=distinct_pr(f)
        f["actor"]=norm(f.author_id)
        f["focal"]=f.project_key.map(co.focal)
        f["self"]=f.actor.eq(f.focal).fillna(False)
        f["ts"]=pd.to_datetime(f.ts,utc=True)
        f["day"]=(f.ts-f.project_key.map(co.start)).dt.days
        assert not f.duplicated(["project_key","repo","thread_id","message_id"]).any()
    assert (rc.self==rc.is_mentee).all() and (norm(rc.mentee_id)==rc.focal).all()
    owners=raw[raw.source_type.eq("pull_request_body")].dropna(subset=["pr","actor"]).groupby("pr").agg(owner=("actor","first"),n=("actor","nunique"),opened=("ts","min"))
    owners.loc[owners.n.ne(1),"owner"]=pd.NA
    for f in [raw,rc]:
        f["owner"]=f.pr.map(owners.owner)
        f.loc[f.ts.lt(f.pr.map(owners.opened)),"owner"]=pd.NA
        f["other_pr"]=f.owner.ne(f.focal).fillna(False)
        f["own_pr"]=f.owner.eq(f.focal).fillna(False)
        f["out"]=f["self"]&f.other_pr&f.source_type.isin(REVIEW)
    rc["inc"]=(~rc["self"])&rc.actor.notna()&~rc.is_bot&rc.own_pr&rc.source_type.isin(REVIEW)
    rc["org"]=rc.project_key.map(co.org)
    rc["year"]=rc.project_key.map(co.year)
    pair=table("v322_interaction_repository_pairs",["project_key","interaction_repository","interaction_repository_strict_eligible"])
    pair["repo"]=norm(pair.interaction_repository)
    pair=pair.groupby(["project_key","repo"],as_index=False).interaction_repository_strict_eligible.all().rename(columns={"interaction_repository_strict_eligible":"strict"})
    rc=rc.merge(pair,on=["project_key","repo"],how="left",validate="m:1")
    rc["strict"]=rc.strict.eq(True)
    assert len(co)==1482 and rc.loc[rc.out,"project_key"].nunique()==229
    return co,raw,rc,pair

_strip=re.compile(r"(?ms)^[ \t]*```[^\n]*\n.*?(?:^[ \t]*```[^\n]*(?:\n|$)|\Z)|(?m:^\s*>[^\n]*)|`[^`\n]+`|https?://\S+|<!--[\s\S]*?-->")
def clean_text(v):
    return " ".join(_strip.sub(" ",str(v)).lower().split())

def cues(frame):
    f=frame.copy()
    f["clean"]=f.body.map(clean_text)
    f["words"]=f.clean.str.split().str.len()
    copy=f[f.pr.notna()].groupby("clean").pr.nunique()
    f["usable"]=f.words.ge(4)&~f.clean.isin(copy[copy.ge(3)].index)
    f["fam"]=0
    for i,pattern in enumerate(SPEC["families"].values()):
        f["fam"]+=f.clean.str.contains(pattern,regex=True,na=False).astype("int16")*(1<<i)
    for k,pattern in SPEC["marks"].items():
        f[k]=f.clean.str.contains(pattern,regex=True,na=False)
    f["technical"]=f.fam.ne(0)
    f["criterion_rationale"]=f.technical&f.rationale
    return f
