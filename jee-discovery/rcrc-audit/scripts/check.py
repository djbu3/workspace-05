"""Offline fixtures and release invariants. No restricted examples or labels are written."""
from pathlib import Path
import sys
import unittest

import pandas as pd
from pandas.testing import assert_frame_equal

from cutoffs import BASE, HORIZONS, MEASURES, analyze_thread
from signals import cues, locator

class PrefixChecks(unittest.TestCase):
    def setUp(self):
        self.t=pd.Timestamp("2024-01-01",tz="UTC")
        self.url="https://github.com/example/project/pull/1#discussion_r101"
        self.body="Please check the integer range before adding the offset."
        self.a=dict(anchor_id="a",request_message_id="101",focal="learner",request_author="reviewer",
                    repo="example/project",project_key="placement",eligible=True,request_timestamp=self.t,episode_lower=self.t)
        self.m=dict(message_id="101",timestamp=self.t,actor="reviewer",body=self.body,
                    source_type="review_comment",artifact_url=self.url)
    def event(self,n,day,actor,text):
        return dict(message_id=str(n),timestamp=self.t+pd.Timedelta(days=day),actor=actor,body=text,
                    source_type="issue_comment",artifact_url=f"https://github.com/example/project/pull/1#issuecomment-{n}")
    def assess(self,anchors,events):
        return pd.DataFrame(analyze_thread(pd.DataFrame(anchors),pd.DataFrame(events))).set_index(["anchor_id","horizon"])
    def test_same_timestamp_and_mutable_future_excluded(self):
        first=self.event(102,0,"learner","Thanks "+self.url)
        later=self.event(103,3,"learner","Thanks "+self.url)
        ref=self.assess([self.a],[self.m,first])
        observed=self.assess([self.a],[self.m,first,later])
        self.assertEqual(observed.at[("a","1d"),"acknowledgment"],0)
        self.assertEqual(observed.at[("a","3d"),"acknowledgment"],1)
        for measure in MEASURES:
            self.assertEqual(ref.at[("a","1d"),measure],observed.at[("a","1d"),measure])
    def test_competing_quotes_and_links(self):
        b=self.a|dict(anchor_id="b",request_message_id="102")
        m2=self.m|dict(message_id="102",artifact_url=self.url.replace("101","102"))
        ambiguous=self.event(103,1,"learner","> "+self.body+"\nI changed the bounds.")
        clear=self.event(104,2,"learner",self.url+"\nI changed the bounds.")
        result=self.assess([self.a,b],[self.m,m2,ambiguous,clear])
        self.assertEqual(result.at[("a","1d"),"revision_claim"],0)
        self.assertEqual(result.at[("a","3d"),"revision_claim"],1)
        self.assertEqual(result.at[("b","3d"),"revision_claim"],0)
    def test_future_anchor_does_not_unlink_past_quote(self):
        direct=self.event(102,1,"learner","> "+self.body+"\nI changed the bounds.")
        m3=self.m|dict(message_id="103",timestamp=self.t+pd.Timedelta(days=4),artifact_url=self.url.replace("101","103"))
        b=self.a|dict(anchor_id="b",request_message_id="103",request_timestamp=m3["timestamp"],episode_lower=m3["timestamp"])
        observed=self.assess([self.a,b],[self.m,direct,m3])
        self.assertEqual(observed.at[("a","1d"),"revision_claim"],1)
    def test_speaker_and_no_global_authorization(self):
        event=self.event(102,1,"elsewhere","I checked. Thanks. "+self.url)
        bare=self.event(103,2,"reviewer","Looks good")
        result=self.assess([self.a],[self.m,event,bare])
        self.assertEqual(result.at[("a","30d"),"any_attributed_action"],0)
        self.assertEqual(result.at[("a","30d"),"requester_any_followup"],1)
    def test_competing_unselected_comment(self):
        msg=self.event(102,1,"learner","> "+self.body+"\nThanks. "+self.url.replace("101","777"))
        result=self.assess([self.a],[self.m,msg])
        self.assertEqual(result.at[("a","1d"),"focal_linked_response"],0)
    def test_outcome_separation(self):
        self.assertTrue(cues("I tried to fix the bug but it still fails.")["explicit_unresolved"])
        self.assertFalse(cues("I have not tested it.")["explicit_check_report"])
        self.assertFalse(cues("I tested this but it is not fixed.")["positive_check_report"])
        self.assertTrue(cues("I retested and the fixture now passes.")["positive_check_report"])
        self.assertIsNone(locator("https://github.com/example/project/pull/1"))
    def test_aggregate_window_invariants(self):
        path=BASE/"tables/prefix-outcomes.csv"
        if not path.exists():
            self.skipTest("optional archive aggregates absent")
        d=pd.read_csv(path).set_index("horizon").loc[HORIZONS[1:]]
        self.assertTrue((d.n==5378).all())
        self.assertTrue((d[MEASURES].diff().iloc[1:]>=0).all().all())
        self.assertTrue((d.revision_claim<=d.focal_linked_response).all())
        self.assertTrue((d.positive_check_report<=d.explicit_check_report).all())
        g=pd.read_csv(BASE/"tables/prefix-competing.csv").groupby("horizon").sum(numeric_only=True)
        self.assertTrue((g.loc[d.index,"n"].values==d.n.values).all())

if __name__=="__main__":
    unittest.main()
