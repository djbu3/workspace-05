"""Small offline regression checks for temporal isolation, estimators and the real acquisition entry point."""
import json
import tempfile
from pathlib import Path
from unittest.mock import patch
import numpy as np
import pandas as pd
from archive import ROOT,attach
from analysis import ratio,benchmark,pilot
from repository_pilot import compile_frame
from suggestions import parse
import collect_reference
from episodes import assess
from api import dt,Unavailable

def run():
    counts=[]
    def test(label,ok):
        if not ok:raise AssertionError(label)
        counts.append(label)
    mark=chr(96)*3;edit=mark+"suggestion\nreturn value\n"+mark
    test("standalone proposal passes",parse(edit)==(True,True,True,False))
    test("empty replacement separate",parse(mark+"suggestion\n"+mark)==(True,False,False,True))
    test("examples inside outer fence excluded",not parse(mark+chr(96)+"md\n"+edit+"\n"+mark+chr(96))[0])
    test("quotation and unclosed proposal excluded",not parse("> "+edit.replace("\n","\n> "))[0] and not parse(mark+"suggestion\nvalue")[0])
    station=pd.Timestamp("2024-06-25T12:00:00Z")
    target=dict(project_key="fake",repo="dummy",pr="dummy#1",actor="reviewer",owner="opener",source_type="review_comment",message_id="9",ts=station,body="Check the upper bound.")
    entries=[]
    for n,(delta,kind,txt) in enumerate([(-24,"pull_request_body","Earlier proposal."),(-2,"commit_message","Use a counter."),(0,"issue_comment","TIED"),(0,"review_comment",target["body"]),(2,"issue_comment","FUTURE")]):
        entries.append(dict(project_key="fake",pr="dummy#1",ts=station+pd.Timedelta(hours=delta),source_type=kind,actor="opener",body=txt,commit_sha=kind=="commit_message",message_id=str(n)))
    q=attach(pd.DataFrame([target]),pd.DataFrame(entries)).iloc[0]
    test("future and tied content excluded",all("FUTURE" not in str(q[k]) and "TIED" not in str(q[k]) for k in ["blocks","strict_blocks"]) and q.same_second_other)
    test("strict context contains only a SHA-linked earlier commit message",q.strict_blocks==[("earlier commit message","Use a counter.")])
    key=pd.DataFrame(dict(case=["a","b","c","d"],stratum=["one","one","two","two"],pi=[1,1,.5,.5],N=[2,2,4,4],n=[2]*4,org=["x","x","y","z"],terse=[True]*4))
    lab=pd.DataFrame(dict(detection=["yes","no","U","yes"],adequacy=["sufficient"]*4,support=["target"]*4,correctness=["U"]*4,seconds=[90.]*4))
    pr=pd.DataFrame(dict(case=key.case,m1=[0]*4,m2=[1]*4,text=[0.]*4,context=[1.]*4,commit=[0.]*4,shuffled=[1.]*4,swap_available=[True]*4))
    est=benchmark(key,pr,lab).set_index("metric")
    test("known paired Brier difference",np.isclose(est.loc["primary_paired_brier_improvement","estimate"],.5))
    test("unknown outcome sharp bounds",np.isclose(est.loc["primary_unknown_lower","estimate"],0) and np.isclose(est.loc["primary_unknown_upper","estimate"],2/3))
    _,flow=pilot(key,lab,lab)
    test("pilot respects unknown and missing outside evidence",flow["both_assessable"]==3 and not flow["pilot_spending_gate_pass"])
    # Actual Phase 3 collector with an in-memory public provider fixture. No network.
    r={"s":{"project_key":"s","program_year":"2024","organization":"invented","selection_probability":"1"}}
    row=dict(project_key="s",program_year="2024",site="invented",frame_disposition="mapped",repo="fiction/engine",frame_evidence="invented project record",
        frame_evidence_at="2024-01-01T00:00:00Z",verified_id="2",verified_logins="fictional-login",identity_evidence="synthetic identity sheet")
    manifest,flow=compile_frame(r,[row],"synthetic test exclusively")
    for bad,label in [({"verified_id":"0"},"invalid identity rejected"),({"frame_evidence_at":"2024-07-01T00:00:00Z"},"post-placement binding rejected")]:
        try:compile_frame(r,[dict(row,**bad)],"synthetic");valid=False
        except ValueError:valid=True
        test(label,valid)
    class Fixture:
        fail=True
        def __init__(self,*args):self.calls=0;self.bytes=0;self.stop=None;self.remaining=55
        def get(self,url,label):
            self.calls+=1
            if label=="repository":return {"id":1,"private":False},{}
            return [dict(number=i,created_at="2024-06-23T00:00:00Z",user={"id":3},state="open",head={"sha":"fakehead"},base={"sha":"fakebase"}) for i in (1,2)],{}
        def pages(self,path,label):
            self.calls+=1
            if label=="timeline":
                return [dict(event="review_requested",id=100,created_at="2024-06-25T00:00:00Z",actor={"id":3},
                             requested_reviewer={"type":"User","id":2})]
            if label=="reviews" and "/2/" in path and type(self).fail:raise Unavailable("synthetic failed page")
            if label=="reviews" and "/1/" in path:
                return [dict(id=10,user={"id":2},submitted_at="2024-06-26T00:00:00Z",state="APPROVED",body="")]
            return []
    with tempfile.TemporaryDirectory() as tmp,patch.object(collect_reference,"Client",Fixture):
        cache=Path(tmp);collect_reference.collect(manifest,cache,55);bundle=list(cache.glob("*/2.json"))[0]
        def outcome(file):
            b=json.loads(file.read_text());subject=collect_reference.digest((cache/"projection-key").read_bytes(),"account",2)
            return assess(b,subject,dt("2024-06-24T00:00:00Z"),dt("2024-07-22T00:00:00Z"),dt("2025-01-01T00:00:00Z"))
        test("incomplete source response stays unknown",outcome(bundle)["episodes"][0]["any14"] is None)
        Fixture.fail=False;collect_reference.collect(manifest,cache,55)
        test("unanswered PR retained after retry",outcome(bundle)["episodes"][0]["any14"] is False)
        test("submitted approval recovered separately",outcome(bundle.parent/"1.json")["episodes"][0]["any14"] is True)
        test("complete historical cache resumes at zero calls",collect_reference.collect(manifest,cache,55)["calls"]==0)
    print("Passed",len(counts),"offline synthetic checks")
if __name__=="__main__":run()
