"""Score independent feasibility ratings; no inferences are generated from blanks."""
import argparse
import csv
import json
from pathlib import Path
import statistics

from pilot import DAYS, FIELDS, OUTCOMES

OPTIONS = {
    "usable_target":{"yes","no","U"},
    "competing_targets":{"none","same_matter","distinct","U"},
    "attribution":{"target","other","both","ambiguous","no_candidate","U"},
    "timing_provenance":{"metadata_only","dated_snapshot","immutable_message","mixed","U"},
}
OPTIONS.update({name:{"yes","not_observed","U"} for name in OUTCOMES})


def load(reader, manifest, day):
    with reader.open(newline="") as stream:
        items = list(csv.DictReader(stream))
    if len(items)!=48 or not items or list(items[0])!=FIELDS:
        raise ValueError("Expected 48 rows with the issued rating schema.")
    rows={v["case"]:v for v in items}
    if len(rows)!=48 or set(rows)!=set(manifest):
        raise ValueError("Case list differs from the assigned sample.")
    for case,r in rows.items():
        if r["cutoff_days"]!=str(day):
            raise ValueError("Wrong cutoff.")
        has_work = any(r[p].strip() for p in FIELDS[2:])
        if not has_work:
            continue
        for field, levels in OPTIONS.items():
            if r[field] not in levels:
                raise ValueError("Incomplete or invalid rating for "+field)
        if not r["seconds"].isdigit() or int(r["seconds"])<=0:
            raise ValueError("Enter the active rating time in positive seconds.")
        if any(r[n]=="U" for n in OUTCOMES) and not r["insufficiency_reason"].strip():
            raise ValueError("Explain indeterminate outcomes using nonidentifying terms.")
        visible=set(manifest[case]["all_ids"])
        allowed=set(manifest[case]["later_ids"])
        rivals=set(r["competing_request_ids"].split())
        supporting=set(r["attribution_action_ids"].split())
        if not rivals <= visible-{manifest[case]["target_id"]} or not supporting <= allowed:
            raise ValueError("Invalid competing request or attribution record.")
        if r["competing_targets"] in {"same_matter","distinct"} and not rivals:
            raise ValueError("Identify the competing request records.")
        if r["attribution"] in {"target","other","both"} and not supporting:
            raise ValueError("Identify the later action that supports attribution.")
        if r["attribution"] in {"other","both"} and not rivals:
            raise ValueError("Which other request did this action address?")
        for field in OUTCOMES:
            evidence=set(r[field+"_evidence"].split())
            if not evidence<=allowed:
                raise ValueError("Evidence outside the visible post-request records.")
            if r[field]=="yes" and not evidence:
                raise ValueError("Positive calls require a cited post-request evidence record.")
    return rows


def analyze(directory, day, reader_a, reader_b):
    if reader_a.resolve()==reader_b.resolve():
        raise ValueError("Provide the two separate readers' files.")
    receipt=json.loads((directory/"custodian-manifest.json").read_text())
    manifest={r["case"]:r for r in receipt if r["cutoff"]==day}
    a,b=(load(path,manifest,day) for path in (reader_a,reader_b))
    paired=[k for k in manifest if a[k]["usable_target"] and b[k]["usable_target"]]
    if not paired:
        print("No paired ratings. No human estimates are available.")
        return
    print(json.dumps({"cutoff_days":day,"assigned":48,"paired":len(paired),"median_active_seconds":[
        statistics.median(int(r[k]["seconds"]) for k in paired) for r in (a,b)]}))
    for field in OUTCOMES:
        both_positive=sum(a[k][field]==b[k][field]=="yes" for k in paired)
        both_negative=sum(a[k][field]==b[k][field]=="not_observed" for k in paired)
        any_u=sum("U" in {a[k][field],b[k][field]} for k in paired)
        both_u=sum(a[k][field]==b[k][field]=="U" for k in paired)
        binary_discord=len(paired)-any_u-both_positive-both_negative
        shared_citation=sum(bool(set(a[k][field+"_evidence"].split()) & set(b[k][field+"_evidence"].split()))
                            for k in paired if a[k][field]==b[k][field]=="yes")
        print(json.dumps(dict(outcome=field,paired=len(paired),both_yes=both_positive,both_not_observed=both_negative,
               discordant_assessable=binary_discord,either_unknown=any_u,both_unknown=both_u,
               raw_exact=(both_positive+both_negative+both_u)/len(paired),joint_yes_shared_source=shared_citation)))
    for field in ["usable_target","competing_targets","attribution","timing_provenance"]:
        print(json.dumps(dict(dimension=field,paired=len(paired),agreed=sum(a[k][field]==b[k][field] for k in paired))))
    # These are agreement diagnostics on a deliberately balanced sample, never prevalence estimates.


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory",type=Path)
    p.add_argument("cutoff",type=int,choices=DAYS)
    p.add_argument("reader_a",type=Path)
    p.add_argument("reader_b",type=Path)
    args=p.parse_args()
    analyze(args.directory,args.cutoff,args.reader_a,args.reader_b)
