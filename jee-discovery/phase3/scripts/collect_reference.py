"""Collect public PR metadata by creation date; no target account enters any URL.
An authorized private manifest binds repo URLs to preplacement evidence. Raw bodies/hunks are discarded.
"""
import argparse,hashlib,hmac,json,os,re,sys
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlparse,parse_qs
from api import Client,Unavailable,dt,utc,write_json
def rank_window(client,repo,start,end):
    """Enumerate ALL creation-date pages intersecting [start,end), including ties at boundaries."""
    cache={}
    def page(i):
        if i not in cache:
            data,h=client.get(f"/repos/{repo}/pulls?state=all&sort=created&direction=asc&per_page=100&page={i}","enumeration")
            if not isinstance(data,list) or any(not r.get("created_at") for r in data):raise Unavailable("damaged PR page")
            if any(a["created_at"]>b["created_at"] for a,b in zip(data,data[1:])):raise Unavailable("PR sort disagreement")
            cache[i]=(data,h)
        return cache[i]
    first,h=page(1)
    if not first:return []
    last=re.search(r'<([^>]+)>;\s*rel="last"',h.get("Link",""))
    lo=1
    if last:
        hi=int(parse_qs(urlparse(last[1]).query)["page"][0])
        while lo<hi:
            mid=(lo+hi)//2;rows,_=page(mid)
            if rows and dt(rows[-1]["created_at"])<start:lo=mid+1
            else:hi=mid
    result=[];prior=None
    while True:
        rows,h=page(lo)
        if rows and prior and rows[0]["created_at"]<prior:raise Unavailable("page boundary shifted")
        for r in rows:
            t=dt(r["created_at"])
            if start<=t<end:result.append(r)
        if not rows or dt(rows[-1]["created_at"])>=end or not re.search(r'rel="next"',h.get("Link","")):break
        prior=rows[-1]["created_at"];lo+=1
    if len({v["number"] for v in result})!=len(result):raise Unavailable("physical PR duplication")
    return result

def digest(key,kind,value):
    if value is None or value=="":return None
    return hmac.new(key,(kind+"\0"+str(value)).encode(),hashlib.sha256).hexdigest()
def project_user(v,key):
    if not isinstance(v,dict):return dict(id=None,login_key=None)
    return dict(id=digest(key,"account",v.get("id")),login_key=digest(key,"login",str(v.get("login") or "").lower()))
def project_pr(pr,key):
    return dict(number=pr["number"],opener=project_user(pr.get("user"),key),created=pr["created_at"],closed=pr.get("closed_at"),
                merged=pr.get("merged_at"),state=pr.get("state"),head_sha=(pr.get("head") or {}).get("sha"),base_sha=(pr.get("base") or {}).get("sha"))
def bundle(client,repo,pr,key,include_artifacts=False):
    n=pr["number"];base=f"/repos/{repo}/pulls/{n}";issue=f"/repos/{repo}/issues/{n}"
    result={"pr":pr,"status":{},"events":[],"reviews":[],"inline":[],"fetched_at":utc()}
    def rows(label,url):
        try:
            out=client.pages(url,label);result["status"][label]="ok";return out
        except Unavailable as e:
            result["status"][label]=str(e);return []
    seen=set()
    for e in rows("timeline",issue+"/timeline"):
        typ=e.get("event")
        if typ not in ["review_requested","review_request_removed","closed","reopened","merged","head_ref_force_pushed","review_dismissed","commented"]:continue
        ident=e.get("node_id") or e.get("id")
        if ident and ident in seen:continue
        if ident:seen.add(ident)
        if e.get("requested_team"):target=e["requested_team"];kind="team"
        elif e.get("requested_reviewer"):
            target=e["requested_reviewer"];account_type=str(target.get("type") or "").lower()
            if target.get("slug") and not target.get("login"):kind="team"
            elif account_type in {"bot","mannequin","user"}:kind=account_type
            else:kind="unknown"
        else:target={};kind="unknown"
        actor=(e.get("user") or e.get("actor")) if typ=="commented" else e.get("actor")
        result["events"].append(dict(kind=typ,id=str(ident) if ident else None,ts=e.get("created_at"),actor=project_user(actor,key),
                            requester=project_user(e.get("review_requester"),key),target_type=kind,
                            target=digest(key,"team" if kind=="team" else "account",target.get("id")),
                            target_login=project_user(target,key)["login_key"] if kind=="user" else None,commit=e.get("commit_id")))
    for r in rows("reviews",base+"/reviews"):
        result["reviews"].append(dict(id=str(r["id"]),actor=project_user(r.get("user"),key),state=(r.get("state") or "").upper(),
                        submitted=r.get("submitted_at"),commit=r.get("commit_id"),body_empty=not str(r.get("body") or "").strip()))
    for c in rows("inline",base+"/comments"):
        result["inline"].append(dict(id=str(c["id"]),actor=project_user(c.get("user"),key),created=c.get("created_at"),
                     parent_review=str(c["pull_request_review_id"]) if c.get("pull_request_review_id") is not None else None,
                     reply_to=str(c["in_reply_to_id"]) if c.get("in_reply_to_id") is not None else None,
                     path_key=digest(key,"path",c.get("path")),commit=c.get("commit_id"),original_commit=c.get("original_commit_id"),
                     has_hunk=bool(c.get("diff_hunk")),original_line=c.get("original_line"),line=c.get("line")))
    if include_artifacts:
        cs=rows("commits",base+"/commits");fs=rows("files",base+"/files")
        result["commits"]=[dict(sha=c.get("sha"),parents=[v.get("sha") for v in c.get("parents",[])]) for c in cs]
        result["files"]=[dict(path_key=digest(key,"path",f.get("filename")),sha=f.get("sha"),patch_available=bool(f.get("patch")),
                             additions=f.get("additions"),deletions=f.get("deletions")) for f in fs]
        if len(cs)>=250:result["status"]["commits"]="at service cap; completeness unverified"
        if len(fs)>=3000:result["status"]["files"]="at service cap; completeness unverified"
    return result
def collect(manifest,directory,budget,artifacts=False):
    os.umask(0o077);directory.mkdir(mode=0o700,parents=True,exist_ok=True)
    if directory.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Keep the private reference cache outside the release directory")
    if not manifest.get("acquisition_authority") or not manifest.get("repositories"):raise ValueError("Supply the actual scope and source bindings for this acquisition")
    keyfile=directory/"projection-key"
    if not keyfile.exists():
        import secrets
        with keyfile.open("xb") as f:f.write(secrets.token_bytes(32))
    key=keyfile.read_bytes()
    plan={digest(key,"frame",s["repo"].lower()+dt(s["window_start"]).isoformat()):s for s in manifest["repositories"]}
    if len(plan)!=len(manifest["repositories"]):raise ValueError("Duplicate frame; combine site memberships before collection")
    planfile=directory/"frame-plan.json"
    if planfile.exists() and json.loads(planfile.read_text())!=plan:raise ValueError("Frame differs from frozen cache plan")
    write_json(planfile,plan)
    client=Client(budget,os.environ.get("JEE_APPROVED_READ_TOKEN"))
    for spec in manifest["repositories"]:
        repo=spec["repo"]
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",repo):raise ValueError("Invalid repository locator")
        start=dt(spec["window_start"]);end=dt(spec["window_end"])
        if start is None or end is None or end-start!=timedelta(days=28):raise ValueError("Expected registered 28-day window")
        if not spec.get("frame_evidence") or not dt(spec["frame_evidence_at"])<start-timedelta(days=28):
            raise ValueError("A dated preplacement repository binding is required for this frame")
        code=digest(key,"frame",repo.lower()+start.isoformat());dest=directory/code;dest.mkdir(mode=0o700,exist_ok=True)
        status_file=dest/"enumeration.json"
        try:
            if status_file.exists() and (state:=json.loads(status_file.read_text())).get("complete"):prs=state["prs"]
            else:
                meta,_=client.get("/repos/"+repo,"repository")
                if meta.get("private") is not False:raise Unavailable("repository is not verified public")
                prs=[project_pr(p,key) for p in rank_window(client,repo,start-timedelta(days=90),end)]
                write_json(status_file,dict(complete=True,as_of=utc(),repository_id=meta.get("id"),spec=spec,prs=prs))
        except Unavailable as e:
            write_json(status_file,dict(complete=False,spec=spec,reason=str(e)));continue
        for pr in prs:
            filename=dest/(str(pr["number"])+".json")
            if filename.exists():
                prior=json.loads(filename.read_text());required=["timeline","reviews","inline"]+(["commits","files"] if artifacts else [])
                if all(prior["status"].get(k)=="ok" for k in required) and dt(prior["fetched_at"])>=end+timedelta(days=14):continue
            if client.stop or client.calls>=budget:break
            b=bundle(client,repo,pr,key,artifacts)
            if filename.exists():
                # A failed re-fetch cannot erase previously complete evidence.
                for label,prop in [("timeline","events"),("reviews","reviews"),("inline","inline"),("commits","commits"),("files","files")]:
                    if prior["status"].get(label)=="ok" and b["status"].get(label)!="ok":
                        b[prop]=prior[prop]
                        if dt(prior["fetched_at"])>=end+timedelta(days=14):
                            b["status"][label]="ok"
            write_json(filename,b)
    return {"calls":client.calls,"bytes":client.bytes,"stop":client.stop,"quota_remaining":client.remaining}
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("manifest",type=Path);ap.add_argument("private_directory",type=Path)
    ap.add_argument("--budget",type=int,default=55);ap.add_argument("--artifact-metadata",action="store_true")
    args=ap.parse_args();print(collect(json.loads(args.manifest.read_text()),args.private_directory,args.budget,args.artifact_metadata))
