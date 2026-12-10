"""Synthetic checks of the collector and state logic. Nothing here is an empirical case."""
from datetime import datetime,timedelta,timezone
from copy import deepcopy
from urllib.parse import urlparse,parse_qs
from api import Unavailable
from collect_reference import bundle,rank_window,digest
from episodes import assess
from design import write
BASE=datetime(2030,1,1,tzinfo=timezone.utc)
def D(n):return BASE+timedelta(days=n)
def T(n):return D(n).isoformat()
def ev(kind,t=3,who="focal",typ="user"):
    return dict(kind=kind,ts=T(t),target=who,target_type=typ,id=kind+str(t),actor={"id":"sender"})
def review(t=5,state="COMMENTED",actor="focal",id="1"):
    return dict(id=id,submitted=T(t) if t is not None else None,state=state,actor={"id":actor})
def frame(events=(),reviews=(),inline=(),close=None):
    return dict(pr=dict(created=T(-8),closed=None if close is None else T(close),merged=None,opener={"id":"someone-else"}),
                events=list(events),reviews=list(reviews),inline=list(inline),status=dict(reviews="ok",inline="ok",timeline="ok"))
def A(b,asof=50):return assess(b,"focal",D(0),D(28),D(asof))
def run():
    cases=[]
    def check(s,assertion):
        assert assertion,s;cases.append(dict(check=s,passed=True))
    r=A(frame());check("no formal record and no action; true opportunity unknown",r["formal"] is False and r["review"] is False)
    r=A(frame([ev("review_requested")]));check("dated request without observed response",r["episodes"][0]["active_outcome"]=="expired_without_visible_response")
    r=A(frame([ev("review_requested")],[review()]));check("later reviewed while active",r["episodes"][0]["primary"] and r["episodes"][0]["active_outcome"]=="active_response")
    r=A(frame([], [review()]));check("observed review without earlier direct record",r["earlier_formal"] is False)
    r=A(frame([ev("review_requested",who="team",typ="team")],[review()]));check("team does not imply individual membership",r["team_seen"] and not r["formal"])
    r=A(frame([ev("review_requested"),ev("review_request_removed",4)],[review(5)]));check("withdrawal competes even with later action",r["episodes"][0]["active_outcome"]=="withdrawn" and r["episodes"][0]["any14"] is True)
    r=A(frame([ev("review_requested"),ev("closed",4),ev("reopened",7),ev("review_requested",8)],[review(10)]))
    check("close, reopen and re-request",len(r["episodes"])==2 and r["episodes"][0]["active_outcome"]=="closed_or_merged" and r["episodes"][1]["active_outcome"]=="active_response" and not r["episodes"][1]["primary"])
    r=A(frame([ev("review_requested")]),asof=12);check("short follow-up is censored",r["episodes"][0]["any14"] is None and r["episodes"][0]["active_outcome"]=="right_censored")
    r=A(frame([ev("review_requested")],[review(3)]));check("tied action and request remains indeterminate",not r["episodes"][0]["primary"] and r["earlier_formal"] is None)
    b=frame([ev("review_requested")]);b["status"]["inline"]="HTTP 403";r=A(b);check("missing endpoint is never evidence of no response",r["review"] is None and r["episodes"][0]["any14"] is None)
    r=A(frame([], [review(actor=None)]));check("missing identifiable reviewer",r["review"] is None)
    r=A(frame([ev("review_requested")],[review(5,"DISMISSED")]));check("dated dismissed review is still a submitted action",r["review"] is True)
    r=A(frame([], [review(None,"PENDING")]));check("pending review excluded",r["review"] is False)
    r=A(frame([ev("review_requested",3)],[review(5,actor="focal")],[dict(id="2",created=T(2),parent_review="1",actor={"id":"focal"})]))
    check("inline draft creation does not backdate public response",len(r["action_ids"])==2 and r["episodes"][0]["primary"])
    b=frame();b["pr"]["opener"]["id"]="focal";check("exclude own change",A(b)["eligibility"]=="own_PR")
    r=A(frame([ev("review_requested",who=None)]));check("deleted request target makes direct history uncertain",r["formal"] is None)
    r=A(frame([ev("review_requested",2),ev("review_requested",4)],[review(18)]));check("reissue does not reset initial risk clock",r["episodes"][0]["any14"] is False and r["episodes"][1]["any14"] is True and r["repeats"]==1)
    # Fake provider paginates chronologically with identical time stamps at page boundaries.
    class Pages:
        def __init__(self,fail=False):self.fail=fail
        def get(self,url,kind):
            p=int(parse_qs(urlparse(url).query)["page"][0])
            if self.fail and p==2:raise Unavailable("missing page")
            h="" if p==3 else f'<https://api.github.com/repos/fake/test/pulls?page={p+1}>; rel="next", <https://api.github.com/repos/fake/test/pulls?page=3>; rel="last"'
            return [dict(number=i,created_at=T(i//100)) for i in range((p-1)*100+1,min(p*100,220)+1)],{"Link":h}
    q=rank_window(Pages(),"fake/test",D(1),D(2));check("historical pagination tie and exclusive end",[i["number"] for i in q]==list(range(100,200)))
    try:rank_window(Pages(True),"fake/test",D(1),D(2));failed=False
    except Unavailable:failed=True
    check("frame with missing page cannot be complete",failed)
    class RawPages:
        def pages(self,url,label):
            return [{"id":7,"event":"review_requested","created_at":T(3),"requested_reviewer":{"type":"User","id":12},"review_requester":{"id":13}}] if label=="timeline" else []
    pk=b"synthetic";b=bundle(RawPages(),"fake/test",dict(number=1,**frame()["pr"]),pk)
    subject=digest(pk,"account",12);e=assess(b,subject,D(0),D(28),D(50))
    check("raw individual REST event survives projection and enters risk set",e["formal"] and e["episodes"][0]["primary"])
    self_event=ev("review_requested");self_event["actor"]["id"]="focal"
    check("self-request is identifiable but excluded from external offers",A(frame([self_event]))["formal"] is False)
    null_event=ev("review_requested");null_event["actor"]["id"]=None
    check("unresolved sender cannot establish an external offer",A(frame([null_event]))["formal"] is None)
    before=ev("commented",1);before["actor"]={"id":"focal"}
    after=ev("commented",10);after["actor"]={"id":"focal"}
    check("only pre-index discussion enters prior involvement",A(frame([before,ev("review_requested")]))["episodes"][0]["prior_PR_involvement"] and
          A(frame([after,ev("review_requested")]))["episodes"][0]["prior_PR_involvement"] is False)
    write("synthetic-reference-checks",cases)
if __name__=="__main__":run()
