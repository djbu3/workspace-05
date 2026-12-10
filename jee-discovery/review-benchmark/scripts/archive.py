"""Offline archive audit and separate pilot draw. Only grouped counts leave the private workspace."""
import argparse
from bisect import bisect_left, bisect_right
import hashlib
import json
import os
from pathlib import Path
import re
import sys

import numpy as np
import pandas as pd

from rules import APPROVAL, CODE, expanded

ROOT=Path(__file__).resolve().parents[1]
DISC=ROOT.parent
sys.path.insert(0,str(DISC/"phase2/scripts"))
from common import load,table
from content_studies import prepare_review

SEED=328497
KEY=["project_key","repo","pr","source_type","message_id"]
DISCUSSION={"issue_comment","review_comment","pull_request_review"}
SHA=re.compile(r"/commits?/([a-f0-9]{40})(?:[?#/]|$)",re.I)
FENCE=re.compile(r"```|~~~")
URL=re.compile(r"(?:https?://|www\.)[^\s<>)]+",re.I)
MENTION=re.compile(r"(?<![\w.])@[\w-]+(?:/[\w.-]+)?")
EMAIL=re.compile(r"[\w.+-]+@[\w.-]+\.[a-z]{2,}",re.I)
def redact(value):
    text=str(value or "")
    for pattern,token in ((URL,"[link]"),(EMAIL,"[email]"),(MENTION,"[account]")):
        text=pattern.sub(token,text)
    return text.strip()
def fingerprint(text):
    return " ".join(text.casefold().split())
def context_excerpt(text,target,limit=520):
    lines=[s for s in redact(text).splitlines() if not s.lstrip().startswith(">")]
    value="\n".join(lines).strip()
    match=fingerprint(value);cue=fingerprint(target)
    if not match or match==cue or (len(cue.split())>=4 and cue in match):return ""
    return value[:limit]
def private_write(path,value):
    temp=path.with_name(path.name+".tmp")
    with os.fdopen(os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600),"w") as f:f.write(value)
    temp.replace(path)
def frame():
    _,_,rc,_=load()
    reviews=prepare_review(rc)
    f=reviews[reviews.out].copy()
    f["message_id"]=f.message_id.astype(str)
    f["m1"]=(f.usable&f.technical).astype(int)
    f["m2"]=f.body.map(expanded)
    f["code"]=f.body.map(lambda s:bool(CODE.search(s)))
    f["fence"]=f.body.map(lambda s:bool(FENCE.search(s)))
    f["terse"]=f.words.le(3)
    f["raw_terse"]=f.body.str.split().str.len().le(3)
    f["assent"]=f.body.map(lambda s:bool(APPROVAL.fullmatch(s)))
    f["blank"]=f.body.str.strip().eq("")
    f["channel"]=f.source_type.map({"pull_request_review":"summary","review_comment":"inline"})
    f["cell"]=f.channel+"_"+np.select([f.terse,f.code],["terse","code"],default="prose")
    assert len(f)==3347 and f.m1.sum()==50 and not f.duplicated(KEY).any()
    return f
def history(f):
    cols=["project_key","repository","pr_number","source_type","message_id","author_id","timestamp","body","artifact_url"]
    h=table("source_v320_interaction_messages",cols)
    h=h[h.pr_number.notna()].copy()
    h["repo"]=h.repository.str.strip().str.lower();h["pr"]=h.repo+"#"+h.pr_number.astype("Int64").astype(str)
    h=h.merge(f[["project_key","pr"]].drop_duplicates(),on=["project_key","pr"],validate="many_to_one")
    h["ts"]=pd.to_datetime(h.timestamp,utc=True)
    h["actor"]=h.author_id.fillna("").str.strip().str.lower()
    h["commit_sha"]=h.source_type.eq("commit_message")&h.artifact_url.fillna("").str.contains(SHA.pattern.replace("([a-f0-9]{40})","[a-f0-9]{40}"),case=False,regex=True)
    h["body"]=h.body.fillna("")
    h["message_id"]=h.message_id.astype(str)
    return h.sort_values(["ts","source_type","message_id"],kind="stable")
def attach(f,h):
    groups={k:(g.ts.tolist(),list(g[["ts","source_type","actor","body","commit_sha","message_id"]].itertuples(index=False,name=None))) for k,g in h.groupby(["project_key","pr"])}
    records=[]
    for r in f.itertuples(index=False):
        times,rows=groups[(r.project_key,r.pr)]
        left=bisect_left(times,r.ts);right=bisect_right(times,r.ts)
        prior=rows[:left];after=rows[right:];target=redact(r.body)
        desc=[];disc=[];commits=[];codequote=[]
        for _,kind,actor,value,has_sha,_ in prior:
            clip=context_excerpt(value,target)
            if not clip:continue
            if kind=="pull_request_body":desc.append(clip)
            if kind in DISCUSSION:
                speaker="same reviewer" if actor==r.actor else "another account" if actor else "unknown speaker"
                disc.append(f"{speaker}: {clip}")
            if has_sha:commits.append(clip)
            if CODE.search(value):
                # Only keep a snippet actually present in the attributed past text.
                match=re.search(r"```[^\n]*\n([\s\S]*?)```|(?<!`)`([^`\n]+)`(?!`)",value)
                if match:
                    snip=context_excerpt(match[1] or match[2] or "",target,240)
                    if snip:codequote.append(snip)
        # Separate sources preserve attribution. Fixed local caps bound both packets and input length.
        blocks=[]
        if disc:blocks.append(("earlier PR discussion",disc[-1]))
        if codequote:blocks.append(("quoted snippet from earlier PR text",codequote[-1]))
        if desc:blocks.append(("PR description snapshot",desc[0]))
        if commits:blocks.append(("earlier commit message",commits[-1]))
        meta=dict(pr_description=bool(desc),prior_discussion=bool(disc),prior_commit_message=bool(commits),
                  prior_quoted_code=bool(codequote),prior_context=bool(blocks),same_second_other=right-left>1,
                  later_opener_discussion=any(k in DISCUSSION and a==r.owner for _,k,a,_,_,_ in after),
                  later_same_reviewer=any(k in DISCUSSION and a==r.actor for _,k,a,_,_,_ in after),
                  later_commit=any(k=="commit_message" for _,k,_,_,_,_ in after))
        records.append(dict(**dict(zip(KEY,[getattr(r,k) for k in KEY])),**meta,target=target,blocks=blocks,
                            strict_blocks=[("earlier commit message",commits[-1])] if commits else []))
    return f.merge(pd.DataFrame(records),on=KEY,validate="one_to_one")
def design(f,private,final_key,old_key):
    final=pd.read_csv(final_key,dtype={k:str for k in KEY+["case"]})
    val=f.merge(final[KEY+["case","stratum","pi","N","n"]],on=KEY,validate="one_to_one")
    assert len(val)==497 and val.m1.sum()==50 and np.allclose(val.pi,val.n/val.N)
    old=pd.read_csv(old_key,usecols=["repo","pr_number"])
    excluded=set(val.pr)|set(old.repo.str.lower()+"#"+old.pr_number.astype(int).astype(str))
    pool=f[~f.pr.isin(excluded)].copy()
    assert not pool.m1.any()
    rng=np.random.default_rng(SEED)
    pieces=[];strata=[]
    for cell,g in pool.sort_values(KEY).groupby("cell"):
        count=min(4,len(g));selected=g.iloc[rng.choice(len(g),size=count,replace=False)].copy()
        selected["stratum"]=cell;selected["N"]=len(g);selected["n"]=count;selected["pi"]=count/len(g)
        pieces.append(selected)
        strata.append(dict(stratum=cell,eligible_actions=len(g),selected=count,inclusion_probability=count/len(g)))
    pilot=pd.concat(pieces).iloc[rng.permutation(sum(len(a) for a in pieces))].reset_index(drop=True)
    pilot["case"]=[f"P{i+1:03d}" for i in range(len(pilot))]
    assert len(pilot)==24 and not set(pilot.pr)&excluded
    for label,d in [("pilot",pilot),("evaluation",val)]:
        keys=d[["case","stratum","pi","N","n","org","pr"]+["channel","terse","code"]].copy()
        private_write(private/(label+"-key.csv"),keys.to_csv(index=False))
        records=[]
        for row in d.itertuples(index=False):
            # The negative control obeys the same chronological cutoff, uses a different PR,
            # and comes from a different target action. It never contains a later answer.
            available=f[(f.channel==row.channel)&(f.pr!=row.pr)&(f.ts<=row.ts)&f.prior_context] if row.blocks else f.iloc[:0]
            if len(available):
                length=sum(len(t) for _,t in row.blocks)
                sizes=available.blocks.map(lambda b:abs(sum(len(t) for _,t in b)-length))
                options=available.loc[sizes.sort_values(kind="stable").index[:20]]
                alternatives=[b for b in options.blocks if b!=row.blocks]
            else:alternatives=[]
            swapped=alternatives[int(rng.integers(len(alternatives)))] if alternatives else []
            records.append(dict(case=row.case,target=row.target,blocks=row.blocks,strict=row.strict_blocks,swapped=swapped,
                            swap_available=bool(swapped),m1=int(row.m1),m2=int(row.m2),channel=row.channel))
        private_write(private/(label+"-inputs.json"),json.dumps(records,ensure_ascii=False))
        if label=="pilot":
            bycase={r["case"]:r for r in records}
            for number in [1,2]:
                packets=[{k:bycase[c][k] for k in ["case","target","blocks","channel"]} for c in rng.permutation(pilot.case)]
                private_write(private/f"pilot-rater-{number}.json",json.dumps(packets,ensure_ascii=False))
    return val,pilot,pool,strata
def audit(f,val,pilot,pool,strata):
    out=ROOT/"tables";out.mkdir(exist_ok=True)
    masks={"all outgoing":f,"six-family negative":f[f.m1==0],"six-family positive":f[f.m1==1],
           "at most three cleaned words":f[f.terse],"at most three source words":f[f.raw_terse],"code markup":f[f.code],
           "inline":f[f.channel=="inline"],"formal summary channel":f[f.channel=="summary"],
           "approval language only":f[f.assent],"497 evaluation":val,"24 pilot":pilot}
    rows=[]
    for label,g in masks.items():
        for field in ["m1","m2","code","fence","blank","assent","pr_description","prior_discussion","prior_commit_message","prior_quoted_code","prior_context","same_second_other","later_opener_discussion","later_same_reviewer","later_commit"]:
            n=int(g[field].sum());rows.append(dict(group=label,feature=field,count=n,denominator=len(g)))
        for a,b in [(0,1),(1,0)]:
            rows.append(dict(group=label,feature=f"m1_{a}_m2_{b}",count=int(((g.m1==a)&(g.m2==b)).sum()),denominator=len(g)))
    pd.DataFrame(rows).to_csv(out/"context-coverage.csv",index=False)
    pd.DataFrame(strata).to_csv(out/"pilot-draw.csv",index=False)
    summary=dict(actions=len(f),pilot_frame=len(pool),pilot=len(pilot),pilot_prs=pilot.pr.nunique(),pilot_sites=pilot.org.nunique(),
                 pilot_placements=pilot.project_key.nunique(),pilot_evaluation_shared_prs=len(set(pilot.pr)&set(val.pr)),
                 eval_n=len(val),eval_prs=val.pr.nunique(),eval_sites=val.org.nunique(),pilot_ratings=0,evaluation_ratings=0)
    (out/"frame.json").write_text(json.dumps({k:int(v) for k,v in summary.items()},indent=2)+"\n")
if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("private",type=Path)
    args=ap.parse_args();private=args.private.resolve()
    if private.is_relative_to(DISC.resolve()):raise ValueError("Choose a private directory outside the research release")
    private.mkdir(mode=0o700,parents=True,exist_ok=True);os.chmod(private,0o700)
    key=DISC.parent/"jee-phase3-private/annotation-key.csv";old=DISC/"private-human-audit/case-key.csv"
    frozen=hashlib.sha256(key.read_bytes()).digest()
    f=frame();f=attach(f,history(f));v,p,pool,strata=design(f,private,key,old);audit(f,v,p,pool,strata)
    assert hashlib.sha256(key.read_bytes()).digest()==frozen
    print("Prepared 24 separate pilot cases and reproduced the frozen 497-case draw.")
