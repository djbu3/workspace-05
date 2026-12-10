"""Report support for same-learner educational classifications without inventing C/D outcomes."""
import csv,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def run():
    tab=ROOT/"tables"
    with (tab/"ab-comparison.csv").open() as f:
        ab={r["metric"]:r for r in csv.DictReader(f) if r["frame"]=="full_roster"}
    sample=json.loads((tab/"sample-draw.json").read_text())
    rows=[]
    for label in "AB":
        record=ab["positive_"+label]
        rows.append([label,"cross_author_review_documented","placement",record["numerator"],record["denominator"],
                     record["estimate"],record["lo"],record["hi"],"existing archive"])
    delta=ab["change_in_evidence_of_any_cross_author_action"]
    rows.append(["B minus A","gained_evidence","placement",delta["numerator"],delta["denominator"],delta["estimate"],delta["lo"],delta["hi"],"paired archive"])
    for source,measure in [("C","cross_author_review_documented"),("D","formal_offer_documented"),("D","14_day_response_after_formal_offer")]:
        rows.append([source,measure,"placement" if measure!="14_day_response_after_formal_offer" else "first person-PR request","","","","","",
                    "linked reference pending; 0 of "+str(sample["selected_placements"])+" selected placements acquired"])
    rows.append(["expert panel","supported_technical_judgment","review action","","","","","","0 of 497 selected actions rated"])
    rows.append(["educator trial","warranted_mentoring_decision","educator-case decision","","","","","","no educator responses"])
    with (tab/"educational-evidence-status.csv").open("w",newline="") as f:
        writer=csv.writer(f);writer.writerow(["source","measure","unit","positive","observed_denominator","estimate","lo","hi","status"]);writer.writerows(rows)
if __name__=="__main__":
    run()
