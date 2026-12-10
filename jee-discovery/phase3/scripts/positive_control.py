"""UI-positive platform control plus two independently archived public event hours."""
from collections import Counter
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import URLError,HTTPError
from datetime import timezone
import csv,gzip,json,re,sys
from api import Client,ROOT,dt,utc,write_json
from api_probe import target,ident

PUBLIC_REPO="microsoft/vscode"
NUM=249273
def archive_hour(t,kind):
    hour=t.astimezone(timezone.utc)
    url=f"https://data.gharchive.org/{hour:%Y-%m-%d}-{hour.hour}.json.gz"
    res={"probe":kind,"hour":hour.strftime("%Y-%m-%dT%H:00Z"),"complete":False}
    counts=Counter()
    try:
        with urlopen(Request(url,headers={"User-Agent":"public-api-conformance"}),timeout=45) as stream:
            res["compressed_advertised_bytes"]=stream.headers.get("Content-Length")
            with gzip.GzipFile(fileobj=stream) as zipped:
                # Only the public product PR is inspected. Other records are discarded.
                for line in zipped:
                    counts["hour_rows"]+=1
                    if b"microsoft/vscode" not in line.lower():continue
                    e=json.loads(line)
                    if (e.get("repo") or {}).get("name","").lower()!=PUBLIC_REPO:continue
                    counts["repository_rows"]+=1
                    payload=e.get("payload") or {};pr=payload.get("pull_request") or {};issue=payload.get("issue") or {}
                    if e.get("type") not in ("PullRequestEvent","PullRequestReviewEvent","PullRequestReviewCommentEvent","IssueCommentEvent"):continue
                    counts["repository_PR_family_rows"]+=1
                    n=payload.get("number") or pr.get("number") or issue.get("number")
                    if n is None:
                        for href in (pr.get("url"),issue.get("url"),e.get("url"),(payload.get("comment") or {}).get("pull_request_url")):
                            match=re.search(r"/(?:pulls|pull|issues)/(\d+)(?:$|[/?#])",str(href))
                            if match:n=int(match[1]);break
                    if n is None:counts["repository_PR_family_unknown_number"]+=1
                    if str(n)!=str(NUM):continue
                    counts["target_events"]+=1
                    if e.get("type")=="PullRequestEvent":
                        a=payload.get("action")
                        counts["target_opened"]+=a=="opened"
                        counts["target_withdrawals"]+=a=="review_request_removed"
                        counts["target_requests"]+=a=="review_requested"
            res["complete"]=True
    except (OSError,EOFError,URLError,ValueError) as e:res["error"]=type(e).__name__
    for k in ["hour_rows","repository_rows","repository_PR_family_rows","repository_PR_family_unknown_number","target_events","target_opened","target_requests","target_withdrawals"]:res[k]=counts[k]
    return res
def main():
    cl=Client(4); p=f"/repos/{PUBLIC_REPO}/pulls/{NUM}"
    pr,_=cl.get(p,"pr");tl=cl.pages(f"/repos/{PUBLIC_REPO}/issues/{NUM}/timeline","timeline")
    pending,_=cl.get(p+"/requested_reviewers","pending")
    current={("user",ident(x)) for x in pending.get("users",[])}|{("team",ident(x)) for x in pending.get("teams",[])}
    adds=[e for e in tl if e.get("event")=="review_requested"]
    rems=[e for e in tl if e.get("event")=="review_request_removed"]
    linked=[e for e in rems if target(e)[1] is not None and any(target(a)==target(e) and a.get("created_at","")<e.get("created_at","") for a in adds)]
    receipt=dict(as_of=utc(),calls=cl.calls,bytes=cl.bytes,timeline_rows=len(tl),requests=len(adds),removals=len(rems),
        removed_with_prior_same_target=len(linked),removed_target_absent_now=sum(target(e) not in current for e in linked),
        explicit_removal_requester=sum(ident(e.get("review_requester")) is not None for e in rems),removal_actor=sum(ident(e.get("actor")) is not None for e in rems))
    write_json(ROOT/"tables/withdrawal-control.json",receipt);print(receipt,flush=True)
    hours=[(dt(pr["created_at"]),"creation")]
    if rems:hours.append((dt(min(e["created_at"] for e in rems)),"withdrawal"))
    out=[]
    for when,kind in hours:
        r=archive_hour(when,kind);out.append(r);print(kind,r["complete"],r["hour_rows"],flush=True)
        write_json(ROOT/"tables/gharchive-hour-audit.json",out)
if __name__=="__main__":main()
