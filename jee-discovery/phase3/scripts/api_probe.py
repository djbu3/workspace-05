"""Unlinked provider-conformance probe. Writes only pooled field counts and a call ledger."""
from collections import defaultdict,Counter
from datetime import datetime,timezone
import csv,re
from api import Client,ROOT,Unavailable,utc,dt,write_json
REPOS=("github/rest-api-description","cli/cli","github/docs")
METRICS=defaultdict(lambda:[0,0])
def obs(arm,name,yes,den=1):
    a=METRICS[(arm,name)];a[0]+=int(yes);a[1]+=int(den)
def ident(x):
    if not isinstance(x,dict):return None
    return x.get("id")
def target(e):
    if e.get("requested_team"):return "team",ident(e["requested_team"])
    if e.get("requested_reviewer"):
        v=e["requested_reviewer"];return ("team" if v.get("slug") and not v.get("login") else "user"),ident(v)
    return "unknown",None

def probe(client,arm,repo,pr,first=False):
    p=f"/repos/{repo}/pulls/{pr['number']}";i=f"/repos/{repo}/issues/{pr['number']}"
    def fetch(label,fn):
        try:
            value=fn();obs(arm,label+"_endpoint_complete",1);return value
        except Unavailable:
            obs(arm,label+"_endpoint_complete",0);return None
    tl=fetch("timeline",lambda:client.pages(i+"/timeline","timeline"))
    reviews=(fetch("reviews",lambda:client.pages(p+"/reviews","reviews")) if arm=="primary" else None)
    inline=(fetch("inline",lambda:client.pages(p+"/comments","inline")) if arm=="primary" else None)
    if arm=="primary":
        obs(arm,"PR_has_opener_id",ident(pr.get("user")) is not None)
        for label in ["created_at","closed_at","merged_at"]:
            obs(arm,"PR_has_"+label,bool(pr.get(label)))
        obs(arm,"PR_has_head_and_base_SHA",bool((pr.get("head") or {}).get("sha") and (pr.get("base") or {}).get("sha")))
        obs(arm,"core_bundle_complete",all(x is not None for x in (tl,reviews,inline)))
    if first:
        current=fetch("current_request_list",lambda:client.get(p+"/requested_reviewers","current")[0])
        if current is not None:
            for kind,key in [("user","users"),("team","teams")]:
                a={ident(x) for x in current.get(key,[])};b={ident(x) for x in pr.get("requested_reviewers" if kind=="user" else "requested_teams",[])}
                obs(arm,"current_"+kind+"_list_agrees_with_PR_snapshot",a==b)
        for kind in ["commits","files"]:
            vs=fetch(kind,lambda:client.pages(p+"/"+kind,kind))
            if vs is not None:
                for f in vs:
                    if kind=="files":
                        obs(arm,"file_has_patch",bool(f.get("patch")))
                        obs(arm,"file_has_blob_sha",bool(f.get("sha")))
                    else:obs(arm,"commit_has_sha",bool(f.get("sha")))
    if reviews is not None:
        for r in reviews:
            obs(arm,"review_has_user_id",ident(r.get("user")) is not None)
            for k in ("state","submitted_at","commit_id"):obs(arm,"review_has_"+k,bool(r.get(k)))
            obs(arm,"submitted_review_empty_body",not str(r.get("body") or "").strip(),1) if r.get("submitted_at") else None
            for v in ["APPROVED","CHANGES_REQUESTED","COMMENTED","DISMISSED","PENDING"]:
                obs(arm,"review_state_"+v,(r.get("state") or "").upper()==v)
    if inline is not None:
        for c in inline:
            for k in ["id","user","created_at","commit_id","original_commit_id","diff_hunk","path","pull_request_review_id","in_reply_to_id","line","original_line"]:
                obs(arm,"inline_has_"+k,bool(c.get(k)))
    if tl is None:return
    for tag in ("review_requested","review_request_removed","closed","merged","reopened","head_ref_force_pushed"):
        obs(arm,"PR_with_"+tag,any(e.get("event")==tag for e in tl))
    req=[e for e in tl if e.get("event")=="review_requested"]
    rem=[e for e in tl if e.get("event")=="review_request_removed"]
    for name,events in [("request",req),("removal",rem)]:
        for e in events:
            k,t=target(e)
            obs(arm,name+"_individual",k=="user" and t is not None)
            obs(arm,name+"_team",k=="team" and t is not None)
            obs(arm,name+"_unknown_target",k=="unknown" or t is None)
            obs(arm,name+"_explicit_requester",ident(e.get("review_requester")) is not None)
            obs(arm,name+"_actor",ident(e.get("actor")) is not None)
            obs(arm,name+"_timestamp",bool(e.get("created_at")))
            obs(arm,name+"_event_id",e.get("id") is not None)
    rv=reviews if reviews is not None else [e for e in tl if e.get("event")=="reviewed"]
    pending={("user",ident(e)) for e in pr.get("requested_reviewers",[])}|{("team",ident(e)) for e in pr.get("requested_teams",[])}
    reqkeys=[(target(e),e["created_at"]) for e in req if target(e)[1] is not None and e.get("created_at")]
    for key,when in reqkeys:
        later_rem=any(target(e)==key and e.get("created_at","")>when for e in rem)
        obs(arm,"request_persists_alongside_later_same_target_removal",later_rem)
        obs(arm,"retained_request_absent_from_current",key not in pending)
        if key[0]=="user":
            found=any(ident(e.get("user"))==key[1] and str(e.get("submitted_at") or "")>when for e in rv)
            obs(arm,"individual_request_persists_alongside_later_submission",found)
            if found:obs(arm,"submitted_target_no_longer_pending",key not in pending)
    if reqkeys:obs(arm,"request_bearing_PR_with_repeated_target",len(set(k for k,t in reqkeys))<len(reqkeys))

def main():
    client=Client(55)
    for arm,page in [("primary",101),("extra_lifecycle",102)]:
        if page==102 and all(METRICS[("primary",k)][0]>0 for k in ["request_persists_alongside_later_same_target_removal","individual_request_persists_alongside_later_submission"]):break
        for repo in REPOS:
            try:
                prs,_=client.get(f"/repos/{repo}/pulls?state=all&sort=created&direction=asc&per_page=3&page={page}","pr_frame")
                obs(arm,"repository_page_complete",len(prs)==3)
            except Unavailable as e:
                obs(arm,"repository_page_complete",0)
                if not client.remaining and client.calls<=2 and not client.stop:raise
                continue
            for j,r in enumerate(prs):
                probe(client,arm,repo,r,first=arm=="primary" and j==0)
    tables=ROOT/"tables"
    with (tables/"api-field-coverage.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(["arm","metric","numerator","observed_denominator"])
        for (arm,name),(yes,n) in sorted(METRICS.items()):w.writerow([arm,name,yes,n])
    report=dict(started=client.started,ended=utc(),api_version="2022-11-28",calls=client.calls,response_bytes=client.bytes,
                quota_remaining=client.remaining,quota_reset_epoch=client.reset,stop=client.stop,
                ledger=[dict(endpoint=k,status=s,calls=n) for (k,s),n in sorted(client.ledger.items())])
    write_json(tables/"api-probe-receipt.json",report);print(report)
if __name__=="__main__":main()
