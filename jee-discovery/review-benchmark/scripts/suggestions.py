"""Count complete top-level suggestion fences. Structural expression only."""
import hashlib
import json
from pathlib import Path
import re
import numpy as np
import pandas as pd
from archive import ROOT,frame

OPEN=re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
SUGGEST=re.compile(r"suggestion(?::[-+]?[0-9]+[-+][0-9]+)?",re.I)
def parse(body):
    token=None;inside=[];outside=[];suggest=False;found=[]
    clean=re.sub(r"<!--[\s\S]*?(?:-->|$)","",body)
    for line in clean.splitlines():
        if token:
            if re.fullmatch(r" {0,3}"+re.escape(token[0])+"{"+str(len(token))+r",}[ \t]*",line):
                if suggest:found.append(bool("\n".join(inside).strip()))
                else:outside.append(line)
                token=None;inside=[];continue
            inside.append(line)
            if not suggest:outside.append(line)
            continue
        m=OPEN.fullmatch(line)
        if m:
            token=m[1];suggest=bool(SUGGEST.fullmatch(m[2].strip())) and token.startswith("`")
            if not suggest:outside.append(line)
        else:outside.append(line)
    if token:outside.append("unclosed block")
    return bool(found),any(found),bool(found) and any(found) and not "\n".join(outside).strip(),bool(found) and not all(found)
def ci(d,matched):
    g=d.assign(matched=matched.astype(int),total=1).groupby("org")[["matched","total"]].sum().to_numpy()
    if len(g)<2:return None,None
    rng=np.random.default_rng(328497)
    v=g[rng.integers(len(g),size=(2000,len(g)))].sum(axis=1)
    return np.quantile(v[:,0]/v[:,1],[.025,.975]).tolist()
def run():
    f=frame()
    features=["complete_fence","nonempty_replacement","standalone_nonempty_replacement","has_empty_replacement"]
    f[features]=[list(parse(x)) for x in f.body]
    rows=[]
    for kind,channel in [("inline",f[f.channel.eq("inline")]),("summary",f[f.channel.eq("summary")])]:
        for feat in features:
            d=channel[channel[feat]];a=int(d.m1.sum());b=int((d.m1|d.m2).sum());lower,upper=ci(d,d.m1.eq(0))
            rows.append(dict(channel=kind,feature=feat,actions=len(d),channel_actions=len(channel),placements=d.project_key.nunique(),sites=d.org.nunique(),
                             baseline_detected=a,baseline_missed=len(d)-a,baseline_missed_fraction=(len(d)-a)/len(d) if len(d) else None,
                             miss_org_boot_lo=lower,miss_org_boot_hi=upper,expanded_detected=b))
    pd.DataFrame(rows).to_csv(ROOT/"tables/structured-suggestions.csv",index=False)
if __name__=="__main__":run()
