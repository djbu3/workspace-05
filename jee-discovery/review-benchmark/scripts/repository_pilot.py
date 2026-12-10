"""Prepare and check the six-site acquisition input offline; collection is a separate command."""
import argparse
import csv
from datetime import datetime,timedelta,timezone
import json
import os
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT.parent/"phase3/scripts"))
from collect_reference import collect
from api import dt
CAL={2023:"2023-05-29",2024:"2024-05-27",2025:"2025-06-02"}
BIND=["repo","frame_evidence","frame_evidence_at","verified_id","verified_logins","identity_evidence","frame_disposition"]
def validate_private(p):
    if p.resolve().is_relative_to(ROOT.parent):raise ValueError("Use a directory outside the public release")
def source_rows(path):
    with path.open(newline="") as f:rows=list(csv.DictReader(f))
    if len(rows)!=12 or len({r["organization"] for r in rows})!=6:raise ValueError("Expected the frozen six-site draw")
    return {r["project_key"]:r for r in rows}
def initialize(roster,output):
    validate_private(output)
    with output.open("x",newline="") as f:
        w=csv.DictWriter(f,fieldnames=["project_key","program_year","site"]+BIND,lineterminator="\n");w.writeheader()
        for key,r in roster.items():w.writerow(dict(project_key=key,program_year=r["program_year"],site=r["organization"],frame_disposition="pending"))
def compile_frame(roster,rows,authority):
    if not authority.strip():raise ValueError("Record the actual applicable acquisition authorization")
    seen=set();specs={};loss=set();mapped=set();ids={};dispositions={}
    for row in rows:
        pk=row["project_key"]
        if pk not in roster:raise ValueError("Unexpected placement")
        r=roster[pk];year=int(r["program_year"]);site=r["organization"]
        if str(year)!=str(row["program_year"]) or site!=row["site"]:raise ValueError("Changed frozen site or year")
        seen.add(pk);disp=row["frame_disposition"].strip()
        if pk in dispositions and dispositions[pk]!=disp:raise ValueError("Conflicting frame dispositions")
        dispositions[pk]=disp
        if disp in {"no_dated_binding","unresolved_identity"}:loss.add(pk);continue
        if disp!="mapped":raise ValueError("Each placement must have a documented disposition")
        required=[k for k in BIND if not row[k].strip()]
        if required:raise ValueError("A mapped row has incomplete fields")
        repo=row["repo"].strip().lower();base=dt(CAL[year]+"T00:00:00+00:00");dated=dt(row["frame_evidence_at"])
        if not re.fullmatch(r"[a-z0-9_.-]+/[a-z0-9_.-]+",repo):raise ValueError("Invalid public repository locator")
        if dated is None or dated.tzinfo is None or dated>=base:raise ValueError("Source binding must predate program start")
        user=int(row["verified_id"]);logins=sorted(set(s.strip().lower() for s in row["verified_logins"].split("|") if s.strip()))
        if user<=0 or not logins or not all(re.fullmatch(r"[a-z0-9][a-z0-9-]*",s) for s in logins):raise ValueError("Unverified account fields")
        if pk in ids and ids[pk]!=user:raise ValueError("Conflicting absolute identity")
        ids[pk]=user
        group=(year,repo)
        spec=specs.setdefault(group,dict(repo=repo,window_start=(base+timedelta(days=28)).isoformat(),window_end=(base+timedelta(days=56)).isoformat(),
                frame_evidence=row["frame_evidence"],frame_evidence_at=dated.isoformat(),placements=[]))
        if any(s["project_key"]==pk for s in spec["placements"]):raise ValueError("Duplicate binding")
        stratum=str(year)+"-"+("one" if sum(v["organization"]==site and int(v["program_year"])==year for v in roster.values())==1 else "multiple")
        spec["placements"].append(dict(project_key=pk,site=site,sampling_stratum=stratum,
            selection_probability=float(r["selection_probability"]),verified_id=user,verified_logins=logins,identity_evidence=row["identity_evidence"],
            placement_binding_evidence=row["frame_evidence"],placement_binding_as_of=dated.isoformat()))
        mapped.add(pk)
    if seen!=set(roster) or loss&mapped:raise ValueError("All frozen placements must be represented")
    if not specs:raise ValueError("No eligible dated binding for collection")
    return dict(acquisition_authority=authority,repositories=list(specs.values())),dict(selected=len(roster),mapped=len(mapped),unmapped=len(loss),repository_windows=len(specs))
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("mode",choices=["init","check","collect"])
    p.add_argument("bindings",type=Path);p.add_argument("--roster",type=Path,default=ROOT.parent.parent/"jee-phase3-private/pilot-placement-key.csv")
    p.add_argument("--authority-file",type=Path);p.add_argument("--cache",type=Path);p.add_argument("--budget",type=int,default=55)
    a=p.parse_args();os.umask(0o077);validate_private(a.bindings);roster=source_rows(a.roster)
    if a.mode=="init":initialize(roster,a.bindings);return
    if a.authority_file is None:raise ValueError("Provide the documented determination via a private file")
    with a.bindings.open(newline="") as f:manifest,flow=compile_frame(roster,list(csv.DictReader(f)),a.authority_file.read_text().strip())
    print("Offline frame check:",json.dumps(flow,sort_keys=True))
    if a.mode=="collect":
        if a.cache is None or a.budget<1:raise ValueError("Provide private cache and a positive call budget")
        validate_private(a.cache)
        print("Aggregate acquisition receipt:",json.dumps(collect(manifest,a.cache,a.budget)))
if __name__=="__main__":main()
