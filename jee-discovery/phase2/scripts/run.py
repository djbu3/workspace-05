"""Run each group separately or all groups. No participant-level outputs are written."""
import argparse
from datetime import datetime,timezone
import json
import time
from common import OUT,load,verify_plan

def main():
    p=argparse.ArgumentParser()
    p.add_argument("group",choices=["text","structure","audit","all"])
    args=p.parse_args()
    verify_plan()
    co,raw,rc,pair=load()
    start=time.monotonic()
    if args.group in ["text","all"]:
        from content_studies import prepare_review,a_study,d_study,e_study
        f=prepare_review(rc)
        a_study(f,raw,co); d_study(f); e_study(f)
    if args.group in ["structure","all"]:
        from structure import study_b,study_c
        study_b(co,raw,rc,pair);study_c(co,raw,rc,pair)
    if args.group in ["audit","all"]:
        from capability import audit
        audit(co,raw,rc,pair)
    receipt=dict(group=args.group,completed_utc=datetime.now(timezone.utc).isoformat(),seconds_after_load=round(time.monotonic()-start,3))
    (OUT/("execution-"+args.group+".json")).write_text(json.dumps(receipt,indent=2)+"\n")
    print(receipt)

if __name__=="__main__": main()
