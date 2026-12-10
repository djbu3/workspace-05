"""Verify the numerical evidence ledger against frozen public aggregates, without collecting data."""
import argparse
import csv
import io
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPRO = HERE.parent / "reproducibility" / "jee-discovery"
PAPER = REPRO / "participation-paper" / "tables"
EARLY = HERE / "earlier-evidence"
ROWS = []
D = Decimal


def record(group, path, subset, calculation, result, reported):
    result = D(str(result))
    expected = D(str(reported))
    rounded = result.quantize(D(1).scaleb(expected.as_tuple().exponent), rounding=ROUND_HALF_UP)
    if rounded != expected:
        raise ValueError(f"{group}: {subset} {calculation} gives {result}, expected {expected}")
    ROWS.append([group, str(path.relative_to(HERE.parent)), subset, calculation, str(result), str(reported)])


def select(name, conditions=None, directory=PAPER):
    path = directory / (name + ".csv")
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    conditions = conditions or {}
    rows = [r for r in rows if all(r[k] == str(v) for k, v in conditions.items())]
    if not rows:
        raise ValueError(f"No rows for {name} {conditions}")
    key = ", ".join(f"{k}={v}" for k, v in conditions.items()) or "all rows"
    return path, key, rows


def cells(group, name, conditions, fields, reports, directory=PAPER):
    path, key, rows = select(name, conditions, directory)
    if len(rows) != 1:
        raise ValueError(f"Ambiguous lookup in {name}: {key}")
    for field, report in zip(fields.split(), reports.split(), strict=True):
        pct = field.startswith("%")
        raw = D(rows[0][field.removeprefix("%")])
        record(group, path, key, field, raw * (100 if pct else 1), report)


def grouped(group, name, conditions, col, report):
    path, key, rows = select(name, conditions)
    record(group, path, key, f"sum({col})", sum(D(r[col]) for r in rows), report)


def historical_json():
    for file, section, values in [
        ("independent-check", "raw_matched_standard", {"cross_placements":230,"focal_placements":697}),
        ("independent-check", "standard_window_boundary", {"source_only":1048,"on_final_calendar_day":1048}),
        ("independent-check", "repeat", {"both_event_types":105,"formal_alone":40,"inline_alone":84}),
        ("review-local_opener", "result", {"focal_action":689,"given":229}),
        ("review-nonbot_opener", "result", {"focal_action":689,"given":227}),
    ]:
        path = EARLY / (file + ".json")
        data = json.loads(path.read_text())[section]
        for name, expected in values.items():
            record("Prior sensitivity or repeated channels",path,section,name,data[name],expected)


def frame_and_roles():
    for label, measure, value in [("roster","placements",1482),("roster","known_accounts",1422),
            ("roster","organizations",215),("retained_links","placements",1070),("retained_links","rows",1573),
            ("raw","rows",526888),("in_window","rows",267689),("in_window","placements",1009)]:
        cells("Frame", "audit-capability", {"construct":label,"measure":measure},"value",str(value),EARLY)
    cells("Frame","source-format-audit",{"source":"data/census/source_v320_interaction_threads.csv"},"rows_parquet","37324",EARLY)
    cells("Frame","sample-flow",{"scope":"roster"},"any_captured_review_on_linked_pr focal_actor cross_author","820 689 229",EARLY)
    for year, total in [(2023,373),(2024,534),(2025,575)]:
        cells("Frame","sample-flow",{"scope":"year_"+str(year)},"cohort",str(total),EARLY)
    for query in ("authored_pr","authored_issue","involved_pr","involved_issue"):
        cells("Search records","audit-search-process",{"query_type":query},"rows succeeded","1574 1574",EARLY)
    for status, n in [("verified_rule_based",596),("high_confidence_provisional",978)]:
        grouped("Link rows","roles-link-status",{"repository_status":status},"size",n)
    grouped("Link rows","roles-link-status",{"expanded_eligible":"True"},"size",1574)
    for k, v in [("records",267689),("flagged",58110),("mismatches",0),("primary_mismatches",0)]:
        grouped("Role equivalence","roles-flag-by-channel",{},k,v)
    for rel, n in [("another account",11903),("focal account",46207)]:
        grouped("Reviewer flag direction","roles-flag-and-direction",{"open_relation":rel},"flagged",n)
    for conditions, n in [({},87082),({"shared":"True"},882),({"shared":"True","focal":"True"},222),
                          ({"mixed_flag":"True","focal":"True"},222)]:
        grouped("Changed roles","roles-same-event-roles",conditions,"events",n)
    for typ, total, cross, percent in [("pull_request_review",1004,940,"93.63"),("review_comment",17037,2407,"14.13")]:
        path, key, r = select("roles-flag-and-direction",{"focal":"True","source_type":typ})
        den = sum(int(x["records"]) for x in r)
        num = sum(int(x["records"]) for x in r if x["open_relation"]=="another account")
        record("Focal endpoints",path,key,"records",den,total)
        record("Focal endpoints",path,key,"records on another account's PR",num,cross)
        record("Focal endpoints",path,key,"100 × other / records",D(100)*num/den,percent)
    for rel,n in [("focal account",14694),("another account",3347)]:
        grouped("Focal endpoints","roles-flag-and-direction",{"focal":"True","open_relation":rel},"records",n)
    grouped("Focal endpoints","roles-flag-and-direction",{"focal":"True"},"records",18041)
    for name,num,active,roster in [("archived_flag",0,"0.00","0.00"),("all_active",689,"100.00","46.49"),
            ("formal",145,"21.04","9.78"),("inline",189,"27.43","12.75"),("all_cross",229,"33.24","15.45")]:
        for frame,den,share in [("focal endpoint-active",689,active),("roster",1482,roster)]:
            cells("Participation indicators","roles-indicators",{"frame":frame,"measure":name},
                  "positive placements %share",f"{num} {den} {share}")
    cells("Own PRs only","roles-indicators",{"measure":"own_only","frame":"focal endpoint-active"},"positive","460")


def boundaries():
    for rule,counts in [("verified","689 229 377 106 85 1556 952"),("primary","689 229 635 209 176 2906 2087")]:
        cond={"scope":rule,"population":"all roster"}
        cells("Boundary counts","roles-boundary-counts",cond,
              "broad_active broad_cross selected_active selected_cross_broad restricted_cross selected_actions_broad restricted_actions",counts)
        for metric,reports in zip(("broad_active_rate","same_placements_all_repositories","restricted_active_rate"),
                (["33.24 28.80 38.14","28.12 20.06 35.86","22.55 14.71 31.24"] if rule=="verified" else
                 ["33.24 28.80 38.14","32.91 28.19 38.30","27.72 22.61 33.13"]),strict=True):
            cells("Scope figure","roles-boundary-sensitivity",{**cond,"metric":metric},"%estimate %lo %hi",reports)
        for metric,reports in zip(("composition","within","total_difference"),
                (["-5.12 -10.39 -0.72","-5.57 -8.12 -3.13","-10.69 -16.22 -5.63"] if rule=="verified" else
                 ["-0.32 -1.43 0.63","-5.20 -7.03 -3.45","-5.52 -7.68 -3.45"]),strict=True):
            cells("Boundary decomposition","roles-boundary-sensitivity",{**cond,"metric":metric},"%estimate %lo %hi",reports)
    path,key,r = select("roles-boundary-counts",{"scope":"verified","population":"all roster"})
    for left,right,n in [("broad_active","selected_active",312),("broad_cross","selected_cross_broad",123),
                     ("selected_cross_broad","restricted_cross",21),("selected_actions_broad","restricted_actions",604)]:
        record("Boundary decomposition",path,key,f"{left} minus {right}",int(r[0][left])-int(r[0][right]),n)
    for pop,expected in [("artifact identity evidence","404 363"),("other identity evidence","285 14")]:
        cells("Identity evidence","roles-boundary-counts",{"scope":"verified","population":pop},"broad_active selected_active",expected)
    for pop,point in [("2023","-13.12"),("2024","-9.79"),("2025","-9.55"),
            ("one earliest endpoint-active placement per account","-10.16"),
            ("exclude top 1% active login by own and cross endpoint volume","-10.50"),
            ("exclude top 1% active organization by own and cross endpoint volume","-12.89")]:
        cells("Boundary sensitivity","roles-boundary-sensitivity",{"scope":"verified","population":pop,"metric":"total_difference"},
              "%estimate",point)
    cells("Site direction","B-within-site-distribution",{"min_strict_active":1},"sites lower same higher","117 52 52 13",EARLY)


def collections():
    for measure, val in [
        ("actions","3347 3675 328 8.93 1.73 15.52"),("submitted_reviews","940 1015 75 7.39 1.15 12.67"),
        ("inline_comments","2407 2660 253 9.51 1.90 17.11"),("sessions_60m","1588 1694 106 6.26 0.97 10.28"),
        ("placement_PRs","1078 1148 70 6.10 0.36 10.65"),("positive_placements","229 236 7 2.97 0.47 5.50")]:
        cells("A/B unit contrasts","collection-metrics",{"linkage":"broad","measure":measure},
              "A B net %net_fraction_B %fraction_lo %fraction_hi",val)
    cells("Recovered activity","collection-metrics",{"linkage":"broad","measure":"actions"},
          "placements organizations increased decreased","1482 215 17 0")
    cells("Binary change","collection-metrics",{"linkage":"broad","measure":"positive_placements"},
          "%net_per_placement %per_placement_lo %per_placement_hi","0.47 0.07 0.98")
    path,key,r=select("collection-metrics",{"linkage":"broad","measure":"positive_placements"})
    for field,share in [("A","15.45"),("B","15.92")]:
        record("Roster prevalence",path,key,"100 × "+field+" / placements",100*D(r[0][field])/D(r[0]["placements"]),share)
    for measure,counts in [("sessions_30m","1658 1770"),("sessions_240m","1486 1584"),("placement_PR_days","1426 1520")]:
        cells("Session alternatives","collection-metrics",{"linkage":"broad","measure":measure},"A B",counts)
    for measure,vals in [("sessions_60m","2.67 -0.16 5.80"),("placement_PRs","2.83 -0.31 6.76"),
                         ("positive_placements","5.96 0.31 11.52")]:
        cells("Paired ratios","collection-metric-contrasts",{"linkage":"broad","measure_1":"actions","measure_2":measure},
              "%omitted_share_difference %lo %hi",vals)
    cells("Omission location","omission-location",{"in_thread_inventory":"False","in_raw_pr":"False","in_raw_event":"False"},
          "recovered_actions affected_placement_prs affected_placements","328 70 17")
    for measure,counts in [("actions",["229 236","176 181","121 127","73 81"]),
                           ("placement_PRs",["229 236","130 135","60 65","28 31"]),
                           ("sessions_60m",["229 236","157 162","81 88","45 47"])]:
        for threshold,expected in zip((1,2,5,10),counts,strict=True):
            a,b=map(int,expected.split())
            cells("Threshold figure","collection-thresholds",{"linkage":"broad","measure":measure,"threshold":threshold},
                  "A B increased decreased",f"{a} {b} {b-a} 0")
    for frame,measure,expected in [("B active, A inactive","actions","139 7"),("A active","actions","189 10"),
                                  ("B active, A inactive","placement_PRs","37 7"),("A active","placement_PRs","33 10")]:
        cells("First and repeated participation","collection-subgroups",{"linkage":"broad","frame":frame,"measure":measure},"net increased",expected)
    for frame,estimate in [("full roster","1482 0.982"),("positive in B","236 0.903"),("positive in A","229 0.978")]:
        cells("Action rankings","collection-ranks",{"linkage":"broad","measure":"actions","rank_frame":frame},"placements spearman",estimate)
    for frame,counts in [("positive in B","1094 25372 20 21 17"),("positive in A","310 23930 20 20 18")]:
        conditions={"linkage":"broad","measure":"actions","rank_frame":frame}
        cells("Rank reversals and ties","collection-ranks",conditions,"strict_reversal ordered_both top_A top_B intersection",counts)
    path,key,r=select("collection-ranks",{"linkage":"broad","measure":"actions","rank_frame":"positive in B"})
    record("Rank reversals and ties",path,key,"100 × strict_reversal / ordered_both",100*D(r[0]["strict_reversal"])/D(r[0]["ordered_both"]),"4.31")
    cells("Per-login ranks","collection-account-ranks",{"linkage":"broad","rank_frame":"B-positive known accounts"},
          "accounts spearman","228 0.900")


def sensitivity():
    for frame, actions, positives in [("year 2023","85 893","1 373"),("year 2024","192 1187","4 534"),("year 2025","51 1595","2 575"),
            ("one placement in organization-year","0 404","0 120"),("earliest per known account","326 3444","5 1422"),
            ("exclude top five A-active organizations","49 2176","1 1338")]:
        cond={"linkage":"broad","frame":frame}
        cells("Collection sensitivity","collection-subgroups",{**cond,"measure":"actions"},"net B",actions)
        cells("Collection sensitivity","collection-subgroups",{**cond,"measure":"positive_placements"},"net placements",positives)
    cells("High-volume accounts","collection-subgroups",{"linkage":"broad","frame":"exclude top 1 percent of A-active accounts","measure":"actions"},"net","328")
    for measure,counts in [("actions","952 1236"),("positive_placements","85 92")]:
        cells("Strict collection","collection-metrics",{"measure":measure,"linkage":"strict"},"A B",counts)
    for unit, fields, counts in [("organization","units_recovered largest_three_recovered removed_by_A_volume","5 279 5"),
                                 ("account","removed_by_A_volume","3")]:
        cells("Concentration","collection-concentration",{"linkage":"broad","unit":unit},fields,counts)
    cells("Engaged donor","B-collection-perspective",{"scope":"broad","frame":"roster","evidence":"other_already_engaged"},
          "union_actions union_positive","3645 235",REPRO/"phase2"/"tables")
    for frame, metric, counts in [("full_roster","change_in_evidence_of_any_cross_author_action","7 1482"),
                                  ("review_active","change_in_evidence_of_any_cross_author_action","7 689")]:
        cells("All seven previously channel-active","ab-comparison",{"frame":frame,"metric":metric},
              "numerator denominator",counts,REPRO/"phase3"/"tables")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true",help="write the ledger after all comparisons succeed")
    args=parser.parse_args()
    historical_json()
    frame_and_roles()
    boundaries()
    collections()
    sensitivity()
    stream=io.StringIO(newline="")
    writer=csv.writer(stream,lineterminator="\n")
    writer.writerow(["claim_group","source","row_selector","field_or_calculation","observed","audited_at_precision"])
    writer.writerows(ROWS)
    output=HERE/"claim-ledger.csv"
    if args.write:
        output.write_text(stream.getvalue(),encoding="utf-8")
    elif output.read_text(encoding="utf-8")!=stream.getvalue():
        raise ValueError("Stored ledger differs from values calculated from frozen aggregates")
    print(f"Verified {len(ROWS)} quantitative cells in {len(set(r[0] for r in ROWS))} claim groups.")


if __name__=="__main__":
    main()
