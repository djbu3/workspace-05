"""Read-only GitHub REST client. Failed or unaffordable pages remain unknown."""
from collections import Counter
from datetime import datetime,timezone
import json,re,time
from urllib.error import HTTPError,URLError
from urllib.parse import urlparse,urlencode
from urllib.request import Request,urlopen,HTTPRedirectHandler,build_opener
from pathlib import Path

BASE="https://api.github.com"
API_VERSION="2022-11-28"
ROOT=Path(__file__).resolve().parents[1]

def dt(s):
    return datetime.fromisoformat(s.replace("Z","+00:00")) if s else None

def utc():
    return datetime.now(timezone.utc).isoformat()

class Unavailable(Exception):
    """Never recode this exception as an empty list."""

class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,hdrs,newurl):
        if urlparse(newurl).scheme!="https" or urlparse(newurl).netloc!="api.github.com":
            raise Unavailable("off-host redirect")
        return super().redirect_request(req,fp,code,msg,hdrs,newurl)

class Client:
    def __init__(self,budget=55,token=None):
        self.budget=budget
        self.token=token
        self.calls=0;self.bytes=0;self.remaining=None;self.reset=None;self.stop=None
        self.ledger=Counter();self.opener=build_opener(SafeRedirect())
        self.started=utc()
    def get(self,url,kind):
        if url.startswith("/"): url=BASE+url
        u=urlparse(url)
        if u.netloc!="api.github.com" or u.scheme!="https":raise ValueError("Unexpected API host")
        for attempt in range(2):
            if self.stop or self.calls>=self.budget or self.remaining==0:raise Unavailable(self.stop or "quota/budget")
            headers={"Accept":"application/vnd.github+json","X-GitHub-Api-Version":API_VERSION,"User-Agent":"phase-three-api-conformance"}
            if self.token:headers["Authorization"]="Bearer "+self.token
            self.calls+=1
            try:
                with self.opener.open(Request(url,headers=headers),timeout=20) as stream:
                    body=stream.read();self.bytes+=len(body);h=stream.headers
                    self.ledger[(kind,stream.status)]+=1
                    self.remaining=int(h["X-RateLimit-Remaining"]) if h.get("X-RateLimit-Remaining") else self.remaining
                    self.reset=h.get("X-RateLimit-Reset",self.reset)
                    return json.loads(body),h
            except HTTPError as e:
                self.ledger[(kind,e.code)]+=1
                if e.code in (403,429) and (e.headers.get("Retry-After") or e.headers.get("X-RateLimit-Remaining")=="0" or e.code==429):
                    self.stop="rate-limited";self.reset=e.headers.get("X-RateLimit-Reset",self.reset)
                    raise Unavailable("rate-limited") from None
                if e.code==403:
                    self.stop="forbidden; inspect permission or secondary limit before retry"
                if e.code not in (500,502,503,504) or attempt:raise Unavailable(f"HTTP {e.code}") from None
                time.sleep(1)
            except (URLError,TimeoutError) as e:
                self.ledger[(kind,0)]+=1
                if attempt:raise Unavailable("transport failure") from e
                time.sleep(1)
    def pages(self,path,kind):
        sep="&" if "?" in path else "?"
        url=BASE+path+sep+"per_page=100";seen=set();data=[]
        while url:
            if url in seen:raise Unavailable("pagination loop")
            seen.add(url);page,h=self.get(url,kind)
            if not isinstance(page,list):raise Unavailable("unexpected page shape")
            data.extend(page)
            nxt=re.search(r'<([^>]+)>;\s*rel="next"',h.get("Link",""))
            url=nxt.group(1) if nxt else None
        return data
def write_json(path,obj):
    path=Path(path);tmp=path.with_suffix(path.suffix+".tmp")
    tmp.write_text(json.dumps(obj,indent=2)+"\n");tmp.replace(path)
