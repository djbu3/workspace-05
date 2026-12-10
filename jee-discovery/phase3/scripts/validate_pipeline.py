"""Offline tests with invented identities, review actions, ratings and educator assignments."""
import json
import tempfile
from pathlib import Path
import numpy as np
import pandas as pd
from analyze_ratings import DIMS, score, estimates
from collect_reference import digest
from design import write
from educator_outcomes import derive
from educators import schedule,analyze
from reference_compare import run
from validate_reference import D,T,frame,ev,review

def checks():
    results=[]
    def check(name,valid):
        if not valid:raise AssertionError(name)
        results.append({"synthetic_check":name,"passed":True})
    with tempfile.TemporaryDirectory() as temp:
        directory=Path(temp)
        key=b"synthetic-only"
        (directory/"projection-key").write_bytes(key)
        subject={"site":"fabricated-site","project_key":"fabricated-study","sampling_stratum":"synthetic","verified_id":10,
                 "identity_evidence":"invented fixture","verified_logins":["fabricated-account"],"selection_probability":.5}
        spec={"repo":"invented/place","window_start":T(0),"window_end":T(28),"placements":[subject]}
        (directory/"frame-plan.json").write_text(json.dumps({"example":spec}))
        cache=directory/"example";cache.mkdir()
        meta={"complete":True,"spec":spec,"prs":[{"number":1},{"number":2}]}
        (cache/"enumeration.json").write_text(json.dumps(meta))
        person=digest(key,"account",10)
        for i in [1,2]:
            e=ev("review_requested",3,person)
            reviews=[review(4,actor=person,id="42")] if i==1 else []
            b=frame([e],reviews)
            b["fetched_at"]=T(50);(cache/(str(i)+".json")).write_text(json.dumps(b))
        # The focal source never discovered PR 1. A pooled donor did. The second invited PR
        # got no response but was indeed discovered in the focal source's thread inventory.
        ix={(D(0).year,spec["repo"],1):pd.DataFrame(dict(project_key=["donor"],login=["fabricated-account"],
                source_type=["pull_request_review"],message_id=["42"],ts=[D(4)]))}
        threads={(D(0).year,spec["repo"],2):{subject["project_key"]}}
        out=directory/"test-out";run(directory,out,original_indexes=(ix,threads))
        tab=pd.read_csv(out/"reference-estimates.csv").set_index("metric")
        check("a respondent hidden in A is recovered from an independent frame",tab.loc["A_positive_placement_among_apparent_negatives_in_complete_frames","estimate"]==1)
        check("unanswered direct request is retained",tab.loc["direct_request_no_observed_response","estimate"]==.5)
        check("pooled donor matches stable physical event",tab.loc["B_event_recall_against_observed_C","estimate"]==1)
        check("source PR capture includes threads lacking any stored message",tab.loc["A_source_PR_capture_answered_minus_unanswered","estimate"]==-1)
        check("singleton site cannot yield a generalizable cluster interval",pd.isna(tab.loc["direct_request_any14","lo"]))
        earlier=ix[(D(0).year,spec["repo"],1)].copy();earlier["ts"]=D(-1)
        run(directory,out,original_indexes=({(D(0).year,spec["repo"],1):earlier},threads))
        clocks=pd.read_csv(out/"reference-estimates.csv").set_index("metric")
        check("stored draft-clock and source omission are distinguishable",clocks.loc["B_event_recall_using_C_publication_clock","estimate"]==1 and clocks.loc["B_event_recall_against_observed_C","estimate"]==0)
        s=schedule(24,4);keydf=pd.DataFrame({"case":range(96),"site":[str(c%32) for c in range(96)],
                   "criterion_resolved":["1"]*96,"allowed_next_steps":["seek_information"]*96,"corroborated_refusal":["unestablished"]*96})
        s["arm"]=s.arm.map(dict(enumerate("ABCD")))
        resp=s[["educator","case"]].copy()
        resp["next_step"]=np.where(s.arm.eq("D"),"seek_information","no_immediate_action")
        resp["participation_interpretation"]="no_public_response"
        scores=derive(resp,s,keydf)
        path=directory/"fiction.csv";scores.to_csv(path,index=False);analyze(path,directory/"analysis.csv")
        res=pd.read_csv(directory/"analysis.csv")
        rd=res[res.outcome.eq("warranted")].set_index("contrast")
        check("known synthetic educator effect recovered with balanced repeated cases",rd.loc["D-A","risk_difference"]==1 and rd.loc["D-A","paired_cases"]==96)
        check("unanswered educator assignment retained as missing",derive(resp.iloc[1:],s,keydf).warranted.isna().sum()==1)
    labels={d:"0" for d in DIMS}
    blank=dict(labels,context="empty_approval",correctness="indeterminate")
    check("empty approval scores unknown",pd.isna(score(blank)))
    good=dict(labels,context="adequate",diagnosis="2",correctness="correct")
    check("terse supported diagnosis can be positive",score(good)==1)
    check("specific wrong diagnosis does not score as sound",score(dict(good,correctness="incorrect"))==0)
    check("partial diagnosis yields indeterminate",pd.isna(score(dict(good,correctness="partly"))))
    fake=pd.DataFrame([dict(stratum="positive",N=2,pi=1.,sound=1.),dict(stratum="positive",N=2,pi=1.,sound=np.nan),
                       dict(stratum="other",N=4,pi=.5,sound=1.),dict(stratum="other",N=4,pi=.5,sound=0.)])
    vis=estimates(fake).set_index("interp")
    check("weighted missing-outcome bounds enclose scorable fraction",
          np.isclose(vis.loc["all_judgment_lower_bound","weighted_estimate"],.5) and
          np.isclose(vis.loc["all_judgment_upper_bound","weighted_estimate"],2/3))
    write("synthetic-pipeline-checks",results)
if __name__=="__main__":
    checks()
