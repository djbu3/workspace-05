"""Verify the provider-published GraphQL SDL; no GraphQL account/token used."""
from urllib.request import Request,urlopen
import re,hashlib
from api import ROOT,utc,write_json
FIELDS={"ReviewRequestedEvent":["id","createdAt","actor","requestedReviewer"],"ReviewRequestRemovedEvent":["id","createdAt","actor","requestedReviewer"],
"PullRequest":["timelineItems","reviewThreads","reviews","headRefOid","baseRefOid","createdAt","closedAt","mergedAt","reviewRequests"],
"PullRequestReview":["id","state","submittedAt","author","commit"],"PullRequestReviewThread":["id","comments","isResolved","isOutdated","path"],
"PullRequestReviewComment":["diffHunk","originalCommit","commit","originalLine","replyTo","pullRequestReview"],
"HeadRefForcePushedEvent":["beforeCommit","afterCommit","createdAt"]}
if __name__=="__main__":
    url="https://docs.github.com/public/fpt/schema.docs.graphql"
    with urlopen(Request(url,headers={"User-Agent":"schema-conformance"}),timeout=30) as f:data=f.read()
    text=data.decode();checks={}
    for name,fields in FIELDS.items():
        block=re.search(r"^type "+name+r"\b[^{]*\{(.*?)^}",text,re.M|re.S)
        comparable=re.sub(r'""".*?"""',"",block[1],flags=re.S) if block else ""
        checks[name]={v:bool(re.search(r"^\s*"+v+r"\s*[:(]",comparable,re.M)) for v in fields}
    union=re.search(r'^union RequestedReviewer\b(.*?)(?=\n\s*\n|\Z)',text,re.M|re.S)
    known=[t for t in ['Bot','EnterpriseTeam','Mannequin','Team','User'] if union and re.search(r'\b'+t+r'\b',union[1])]
    write_json(ROOT/"tables/graphql-schema-audit.json",dict(as_of=utc(),source=url,sha256=hashlib.sha256(data).hexdigest(),bytes=len(data),
                field_checks=checks,requested_reviewer_union=known,published_union_declaration=union[0].strip() if union else None))
    print(sum(sum(d.values()) for d in checks.values()),"of",sum(len(d) for d in checks.values()),"fields checked")
