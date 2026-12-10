"""Observe A versus B on the authorized archive; construct a new, locally blinded action sample."""
import hashlib,hmac,os,secrets,sys
from collections import Counter
import numpy as np
import pandas as pd
from design import ROOT,OLD,SRC,PRIVATE,TABLES,SEED,write,private_csv,check_frozen
sys.path.insert(0,str(OLD/"phase2/scripts"))
from common import load,REVIEW
from content_studies import prepare_review
from supplement import invitation_union
def ratio(d,numerator,denominator):
    # Return the observed finite-frame fraction and a site resampling sensitivity interval.
    g=d.groupby("org")[[numerator,denominator]].sum().to_numpy(dtype=float)
    n,y=g.sum(axis=0)[1],g.sum(axis=0)[0]
    lo=hi=np.nan
    if n and len(g)>=2:
        rng=np.random.default_rng(SEED);b=g[rng.integers(len(g),size=(2000,len(g)))].sum(axis=1);ok=b[:,1]>0
        if ok.any():lo,hi=np.quantile(b[ok,0]/b[ok,1],[.025,.975])
    return dict(numerator=int(y),denominator=int(n),estimate=y/n if n else None,lo=lo,hi=hi,clusters=len(g),denominator_clusters=int((g[:,1]>0).sum()))
def counts(co,raw,rc,links):
    r=rc[rc.source_type.isin(REVIEW)&rc.owner.notna()&rc.actor.notna()&rc.actor.ne(rc.owner)].rename(columns={"project_key":"source","focal":"source_focal","org":"source_org"})
    targets=links.join(co[["focal","year","org"]],on="project_key").rename(columns={"focal":"actor"})
    h=r.merge(targets[["project_key","year","repo","actor","org"]],on=["year","repo","actor"])
    h["personal"]=h.project_key.eq(h.source);h=h[h.personal|h.actor.ne(h.source_focal)]
    key=["project_key","repo","pr","source_type","message_id"]
    e=h.groupby(key,as_index=False).personal.max()
    personal=e[e.personal];by=co[["org","year","focal"]].copy()
    by["nA"]=personal.groupby("project_key").size().reindex(by.index,fill_value=0)
    by["nB"]=e.groupby("project_key").size().reindex(by.index,fill_value=0)
    by["miss"]=by.nB-by.nA;by["a"]=by.nA.gt(0).astype(int);by["b"]=by.nB.gt(0).astype(int)
    by["up"]=by.b-by.a;by["one"]=1;by["a_negative"]=1-by.a
    active=rc[rc["self"]&rc.source_type.isin(REVIEW)].project_key.unique()
    any_public=rc.loc[rc["self"],"project_key"].unique()
    by["site_size"]=by.groupby(["org","year"]).org.transform("size")
    rows=[]
    for name,g in [("full_roster",by),("review_active",by[by.index.isin(active)]),("no_focal_activity_in_A",by[~by.index.isin(any_public)]),
                   ("single_placement_site_year",by[by.site_size.eq(1)]),("multiple_placement_site_year",by[by.site_size.gt(1)])]:
        for lab,num,den in [("change_in_evidence_of_any_cross_author_action","up","one"),("recovery_among_A_no_cross_author_action","up","a_negative"),
                            ("A_fraction_of_B_actions","nA","nB"),("B_actions_missing_in_A","miss","nB"),
                            ("positive_A","a","one"),("positive_B","b","one")]:
            rows.append(dict(frame=name,metric=lab,**ratio(g,num,den)))
    write("ab-comparison",rows)
    assert len(e)==3675 and len(personal)==3347 and by.up.sum()==7
    forms,_=invitation_union(co,raw,rc,links,return_frames=True)
    b=forms["either"].copy();sa=set(zip(forms["personal"].project,forms["personal"].pr))
    b["caught"]=[int((p,pr) in sa) for p,pr in zip(b.project,b.pr)];b["unit"]=1
    tabs=[]
    for label,g in [("all",b),("later_review",b[b.yes]),("no_later_review",b[~b.yes])]:
        tabs.append(dict(group=label,**ratio(g,"caught","unit")))
    write("informal-request-capture",tabs)
    b["ans"]=b.yes.astype(int);b["unans"]=1-b.ans;b["cy"]=b.caught*b.ans;b["cn"]=b.caught*b.unans
    g=b.groupby("org")[["cy","ans","cn","unans"]].sum();a=g.to_numpy()
    def rd(t):return t[...,0]/t[...,1]-t[...,2]/t[...,3]
    point=rd(a.sum(axis=0));rng=np.random.default_rng(SEED);res=a[rng.integers(len(a),size=(2000,len(a)))].sum(axis=1)
    lo,hi=np.quantile(rd(res[(res[:,1]>0)&(res[:,3]>0)]),[.025,.975])
    leave=a.sum(axis=0)-a;leave=rd(leave[(leave[:,1]>0)&(leave[:,3]>0)])
    write("informal-response-difference",[dict(answered=int(b.ans.sum()),unanswered=int(b.unans.sum()),sites=len(a),risk_difference=point,lo=lo,hi=hi,leave_one_min=min(leave),leave_one_max=max(leave))])
    df=pd.read_parquet(SRC/"data/census/source_v320_messages_verified_roles.parquet",columns=["source_type","message_id","artifact_url"])
    df=df[df.source_type.isin(REVIEW)].copy()
    ext=df.artifact_url.str.extract(r"#(?:discussion_r|pullrequestreview-|r)(\d+)$",expand=False)
    df["id_in_url_matches"]=ext.eq(df.message_id.astype(str));df["numeric_id"]=df.message_id.astype(str).str.fullmatch(r"\d+")
    write("source-id-audit",df.groupby("source_type").agg(rows=("source_type","size"),numeric=("numeric_id","sum"),matching_URL_fragment=("id_in_url_matches","sum")).reset_index())

def blind(co,rc):
    allreviews=prepare_review(rc);fr=allreviews[allreviews.out].copy()
    fr["screen"]=fr.usable&fr.technical;fr["brief"]=np.where(fr.words.le(8),"0-8","9+")
    diag=[]
    for flag,g in fr.groupby('screen'):
        for name,mask in [('code_span',g.body.str.contains(r'(?<!`)`[^`\n]+`(?!`)',regex=True,na=False)),('fenced_block',g.body.str.contains('```',regex=False,na=False)),('under_four_clean_words',g.words.lt(4)),('inline_channel',g.source_type.eq('review_comment'))]:
            diag.append(dict(screen_positive=bool(flag),feature=name,count=int(mask.sum()),actions=len(g)))
    write('lexical-coverage',diag)
    fr["stratum"]=np.where(fr.screen,"positive",fr.source_type+"_"+fr.brief)
    neg=fr[~fr.screen];size=neg.stratum.value_counts().sort_index()
    planned=pd.read_csv(TABLES/"annotation-precision.csv")
    target=int(planned[(planned.design_effect==1.5)&(planned.evaluable==.8)].iloc[0]["draw"])
    # Give each negative channel × length stratum a floor of 20; allocate the remainder proportionally.
    n=size.clip(upper=20).astype(int);left=target-int(n.sum());rem=size-n
    quotas=left*rem/rem.sum();n+=np.floor(quotas).astype(int)
    for k in (quotas-np.floor(quotas)).sort_values(ascending=False).index[:target-int(n.sum())]:n[k]+=1
    n["positive"]=int(fr.screen.sum());rng=np.random.default_rng(SEED+4);pieces=[];stats=[]
    for k,g in fr.sort_values(["project_key","repo","pr","source_type","message_id"]).groupby("stratum"):
        q=g.iloc[rng.permutation(len(g))[:int(n[k])]].copy();q["N"]=len(g);q["n"]=len(q);q["pi"]=len(q)/len(g)
        pieces.append(q);stats.append(dict(stratum=k,population=len(g),selected=len(q),sampling_fraction=len(q)/len(g),frame_organizations=g.org.nunique(),selected_organizations=q.org.nunique()))
    sample=pd.concat(pieces).copy();assert len(sample)==497 and fr.screen.sum()==50
    keypath=PRIVATE/"case-secret.bin"
    if not keypath.exists():
        with os.fdopen(os.open(keypath,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb") as f:f.write(secrets.token_bytes(32))
    secret=keypath.read_bytes()
    def token(row):
        return hmac.new(secret,("\0".join(str(row[x]) for x in ["project_key","repo","pr","source_type","message_id"])).encode(),hashlib.sha256).hexdigest()[:18]
    sample["case"]=sample.apply(token,axis=1);assert sample.case.nunique()==len(sample)
    private_csv(sample[["case","project_key","org","repo","pr","source_type","message_id","stratum","N","n","pi"]],"annotation-key.csv")
    dims=["context","social","coordination","clarification","diagnosis","criterion","justification","actionable","alternative","correctness","notes"]
    for i in [1,2]:
        form=sample.iloc[rng.permutation(len(sample))][["case"]].copy()
        for col in dims:form[col]=""
        private_csv(form,f"blinded-rater-{i}.csv")
    write("judgment-sample-strata",stats)
    original=pd.read_csv(OLD/"private-human-audit/case-key.csv")
    rows=[]
    for name,s,prob in [("old_all",original,"action_inclusion_probability"),("old_outgoing",original[original.relation.eq("other opener")],"action_inclusion_probability"),("new_all",sample,"pi"),("new_screen_negative",sample[~sample.screen],"pi"),("new_screen_positive",sample[sample.screen],"pi")]:
        weight=1/s[prob];rows.append(dict(sample=name,actions=len(s),placements=s.project_key.nunique(),organizations=(s.org if "org" in s else s.project_key.map(co.org)).nunique(),
                         distinct_PRs=len(s.drop_duplicates(["repo","pr" if "pr" in s else "pr_number"])),kish=weight.sum()**2/(weight**2).sum(),human_ratings=0))
    write("judgment-sample-audit",rows)
if __name__=="__main__":
    check_frozen();co,raw,rc,pair=load();counts(co,raw,rc,pair);blind(co,rc)
