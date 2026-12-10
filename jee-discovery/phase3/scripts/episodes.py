"""Resolve a single subject–PR record and request episodes from minimized reference data."""
from datetime import timedelta
from api import dt
GOOD={"APPROVED","CHANGES_REQUESTED","COMMENTED","DISMISSED"}
def actions(b):
    """A missing actor/time/parent remains unresolved. Do not count a draft as a submission."""
    out=[];unknown=[]
    parents={r["id"]:r for r in b["reviews"]}
    for r in parents.values():
        if r["state"]=="PENDING":continue
        if r["state"] not in GOOD or not r.get("submitted"):
            unknown.append((r["actor"].get("id"),None));continue
        t=dt(r["submitted"]);actor=r["actor"].get("id")
        if actor:out.append((actor,t,"pull_request_review",r["id"]))
        else:unknown.append((None,t))
    for c in {v["id"]:v for v in b["inline"]}.values():
        r=parents.get(c.get("parent_review"));actor=c["actor"].get("id")
        if r and r["state"]=="PENDING":continue
        if not c.get("created") or not r or r["state"] not in GOOD or not r.get("submitted"):
            unknown.append((actor,None));continue
        t=max(dt(c["created"]),dt(r["submitted"]))
        if actor:out.append((actor,t,"review_comment",c["id"]))
        else:unknown.append((None,t))
    return sorted(out,key=lambda v:(v[1],v[2],v[3])),unknown

def state_at(pr,events,t):
    created=dt(pr["created"])
    if created>t:return "not_created"
    trans=[(dt(e["ts"]),e["kind"]) for e in events if e["kind"] in {"closed","reopened","merged"} and e.get("ts") and dt(e["ts"])<=t]
    if any(e["kind"] in {"closed","reopened","merged"} and not e.get("ts") for e in events):return "unknown"
    close=dt(pr.get("closed"));merge=dt(pr.get("merged"))
    if close and close<=t:trans.append((close,"closed"))
    if merge and merge<=t:trans.append((merge,"merged"))
    if not trans:return "open"
    if any(k=="merged" for _,k in trans):return "closed"
    last=max(a for a,k in trans);kinds={k for a,k in trans if a==last}
    if "reopened" in kinds and "closed" in kinds:return "unknown"
    return "open" if "reopened" in kinds else "closed"

def assess(b,target,start,end,asof):
    pr=b["pr"];ev=b["events"];allacts,unknown=actions(b)
    rv_ok=all(b["status"].get(k)=="ok" for k in ("reviews","inline"))
    tl_ok=b["status"].get("timeline")=="ok"
    acts=[(t,c,i) for u,t,c,i in allacts if u==target]
    def unknown_action(l,h):
        return any(u in {None,target} and (t is None or l<=t<=h) for u,t in unknown)
    def sender(e):
        return (e.get("requester") or {}).get("id") or (e.get("actor") or {}).get("id")
    addressed=[e for e in ev if e["kind"]=="review_requested" and e.get("target_type")=="user" and e.get("target")==target]
    reqs=sorted(dt(e["ts"]) for e in addressed if sender(e) not in {None,target} and e.get("ts"))
    team=any(e["kind"]=="review_requested" and e.get("target_type")=="team" and (not e.get("ts") or dt(e["ts"])<end) for e in ev)
    def unknown_request_by(limit):
        return any(e["kind"]=="review_requested" and (e.get("target_type")=="unknown" or e.get("target") is None or
                   (e.get("target")==target and (not e.get("ts") or sender(e) is None)))
                   and (not e.get("ts") or dt(e["ts"])<=limit) for e in ev)
    during=[a for a in acts if start<=a[0]<end]
    formal_in=[t for t in reqs if start<=t<end]
    prior_direct=any(t<during[0][0] for t in reqs) if during else None
    if during and not prior_direct and (not tl_ok or unknown_request_by(during[0][0]) or any(t==during[0][0] for t in reqs)):prior_direct=None
    s=state_at(pr,ev,start)
    reopened=any(e["kind"]=="reopened" and e.get("ts") and start<=dt(e["ts"])<end for e in ev)
    incident=start<=dt(pr["created"])<end
    if incident or reopened:eligibility="eligible"
    elif not tl_ok or s=="unknown":eligibility="unknown"
    else:eligibility="eligible" if s=="open" else "closed_through_window"
    result=dict(eligibility=eligibility,incident=incident,review=True if during else (False if rv_ok and asof>=end and not unknown_action(start,end) else None),
                formal=True if formal_in else (False if tl_ok and asof>=end and not unknown_request_by(end) else None),
                earlier_formal=prior_direct,team_seen=team,self_requests=sum(sender(e)==target for e in addressed),
                complete_action_history=rv_ok and asof>=end and not unknown_action(start,end),
                action_ids={(c,i) for t,c,i in during},episodes=[],repeats=0)
    if pr["opener"].get("id")==target:result["eligibility"]="own_PR";return result
    if pr["opener"].get("id") is None:result["eligibility"]="unknown_opener";return result
    if not formal_in:return result
    for index,t in enumerate(formal_in):
        h=t+timedelta(days=14);limit=min(h,asof)
        prior=any(a[0]<t for a in acts);same=any(a[0]==t for a in acts)
        # Historical unlinked activity can make the first-ever qualification uncertain.
        earlier_unknown=unknown_action(dt(pr["created"]),t) or not rv_ok
        later=[a[0] for a in acts if t<a[0]<=limit]
        response=min(later) if later else None
        removal=[dt(e["ts"]) for e in ev if e["kind"]=="review_request_removed" and e.get("target_type")=="user" and e.get("target")==target and e.get("ts") and t<=dt(e["ts"])<=limit]
        competing=[(a,"withdrawn") for a in removal]
        for e in ev:
            if e["kind"] in {"closed","merged"} and e.get("ts") and t<=dt(e["ts"])<=limit:competing.append((dt(e["ts"]),"closed_or_merged"))
        for field in ("closed","merged"):
            x=dt(pr.get(field))
            if x and t<=x<=limit:competing.append((x,"closed_or_merged"))
        unresolved_removal=any(e["kind"]=="review_request_removed" and (e.get("target") is None or not e.get("ts")) and (not e.get("ts") or t<=dt(e["ts"])<=limit) for e in ev)
        candidates=competing+([(response,"active_response")] if response else [])
        ambiguous=not rv_ok or not tl_ok or unresolved_removal or unknown_action(t,limit)
        if candidates:
            earliest=min(a for a,k in candidates);types={k for a,k in candidates if a==earliest}
            endpoint=next(iter(types)) if len(types)==1 and earliest>t and not ambiguous else "indeterminate"
        elif ambiguous:endpoint="indeterminate"
        elif asof<h:endpoint="right_censored"
        else:endpoint="expired_without_visible_response"
        state=state_at(pr,ev,t)
        fixed=True if response else (False if rv_ok and asof>=h and not unknown_action(t,h) and not same else None)
        previous=[a for a in reqs if a<t]
        primary=(index==0 and not prior and not same and not earlier_unknown and tl_ok and state=="open" and not unknown_request_by(t) and reqs.count(t)==1)
        prior_discussion=any(e["kind"]=="commented" and (e.get("actor") or {}).get("id")==target and e.get("ts") and dt(e["ts"])<t for e in ev)
        discussion_uncertain=not tl_ok or any(e["kind"]=="commented" and not (e.get("actor") or {}).get("id") and
                                               (not e.get("ts") or dt(e["ts"])<t) for e in ev)
        involvement=True if prior or prior_discussion else (None if earlier_unknown or discussion_uncertain else False)
        result["episodes"].append(dict(ts=t.isoformat(),primary=primary,prior_review=prior,prior_PR_involvement=involvement,same_time=same,earlier_unresolved=earlier_unknown,
                    repeated=index>0,prior_dated_direct_requests=len(previous),calendar_complete=asof>=h,any14=fixed,active_outcome=endpoint,state_at_request=state))
    result["repeats"]=max(len(formal_in)-1,0)
    return result
