"""Score approved, blinded educator decisions against a locked case key, in private."""
import argparse
from pathlib import Path
import pandas as pd

STEPS = {"offer_supported_practice","acknowledge_practice","seek_information","no_immediate_action"}

def derive(responses, assignments, criterion):
    if responses.duplicated(["educator","case"]).any() or assignments.duplicated(["educator","case"]).any():
        raise ValueError("Each educator may see each case once")
    if criterion.case.duplicated().any() or criterion.case.isna().any():
        raise ValueError("A single independently locked case key is required")
    codes = assignments[["educator","case","arm"]].merge(criterion,on="case",validate="many_to_one",how="left")
    if codes.site.isna().any():
        raise ValueError("Every assigned case needs a site and key, even when unresolvable")
    records = codes.merge(responses,on=["educator","case"],how="left",validate="one_to_one",indicator=True)
    if len(responses)!=records._merge.eq("both").sum():
        raise ValueError("Response outside the assignment")
    scored=[]
    for r in records.itertuples():
        key=set((r.allowed_next_steps or "").split("|"))
        choice=r.next_step if pd.notna(r.next_step) else ""
        if choice and choice not in STEPS:
            raise ValueError("Unknown mentoring decision")
        keyable=str(r.criterion_resolved)=="1"
        if keyable and not (key and key<=STEPS):
            raise ValueError("Resolved case requires at least one prespecified acceptable action")
        observation=r.participation_interpretation if pd.notna(r.participation_interpretation) else ""
        refusal_status=str(r.corroborated_refusal)
        # A definite refusal attribution is unwarranted if independent evidence contradicts it
        # or the sealed key records that it cannot be established. Keep missing responses missing.
        negative=None
        if observation:
            if observation not in {"review_observed","no_public_response","insufficient_evidence","learner_declined"}:
                raise ValueError("Unknown participation interpretation")
            if refusal_status in {"yes","no","unestablished"}:
                negative=int(observation=="learner_declined" and refusal_status!="yes")
        scored.append(dict(educator=r.educator,case=r.case,site=r.site,arm=r.arm,
            criterion_resolved=int(keyable),warranted=int(choice in key) if choice and keyable else None,
            offers_more_practice=int(choice=="offer_supported_practice") if choice else None,
            asks_for_information=int(choice=="seek_information") if choice else None,
            unwarranted_negative=negative))
    return pd.DataFrame(scored)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ["responses","assignment","criterion","private_output"]:
        parser.add_argument(name,type=Path)
    args=parser.parse_args()
    if args.private_output.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Keep the linked scores outside the public release")
    frames=[pd.read_csv(p,dtype=str,keep_default_na=False) for p in (args.responses,args.assignment,args.criterion)]
    derive(*frames).to_csv(args.private_output,index=False)
