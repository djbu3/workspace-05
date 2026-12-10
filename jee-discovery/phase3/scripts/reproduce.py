"""Verify a public release, reproduce aggregate-only checks, or reanalyze the authorized originals."""
import argparse
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
MANIFEST=ROOT/"release-sha256.json"
REQUIRED="""DATA-ACQUISITION-FEASIBILITY INDEPENDENT-SAMPLING-PROTOCOL HISTORICAL-INVITATION-AUDIT
COLLECTION-BIAS-ANALYSIS MEASUREMENT-VALIDITY-RESULTS PHASE2-REPLICATION-RESULTS HUMAN-VALIDATION-PROTOCOL
EDUCATIONAL-CONSEQUENCES FOCUSED-NOVELTY-AUDIT NEGATIVE-FINDINGS JEE-GO-NO-GO FINAL-RECOMMENDATION""".split()
def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def public_files():
    paths=[]
    for p in sorted(ROOT.rglob("*")):
        if p.is_symlink():raise ValueError("Release contains symlink")
        if not p.is_file() or p==MANIFEST:continue
        if p.suffix not in {".md",".py",".json",".csv",".graphql",".svg"}:
            raise ValueError("Unexpected public file "+p.name)
        paths.append(p)
    return paths
def run(name):
    proc=subprocess.run([sys.executable,"-B",str(ROOT/"scripts"/name)],check=True,
                        env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1","MPLBACKEND":"Agg"})
    return proc.returncode
def verify_designs():
    for receipt,doc in [("freeze","registered-design"),("platform-positive-control","platform-positive-control"),
                        ("lexical-coverage","lexical-coverage"),("team-control","team-control")]:
        obj=json.loads((ROOT/"protocol"/(receipt+".json")).read_text())
        if sha(ROOT/"protocol"/(doc+".md"))!=obj["sha256"]:raise ValueError("Design hash failed for "+doc)
def verify_docs():
    for name in REQUIRED:
        if not (ROOT/(name+".md")).is_file():raise ValueError("Required report missing: "+name)
    for doc in ROOT.rglob("*.md"):
        for target in re.findall(r"\]\(([^)\s]+)\)",doc.read_text()):
            if "://" in target or target.startswith("#"):continue
            if not (doc.parent/target.split("#",1)[0]).exists():raise ValueError("Broken link: "+doc.name+" -> "+target)
def verify_originals():
    from design import check_frozen,SRC
    print("Verified frozen phases:",check_frozen(),flush=True)
    with (ROOT.parent/"phase2/tables/file-audit.csv").open() as f:rows=list(csv.DictReader(f))
    for r in rows:
        if sha(SRC/r["path"])!=r["sha256"]:raise ValueError("Original archive digest mismatch")
    print("Verified original tracked archive objects:",len(rows),flush=True)
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public",action="store_true",help="Rebuild synthetic checks, sizing simulation, table and figures offline")
    parser.add_argument("--archive",action="store_true",help="Rebuild Phase 3 A/B aggregates and private draw in an authorized full checkout")
    parser.add_argument("--seal",action="store_true",help="Build the distribution manifest after inspecting the release")
    args=parser.parse_args()
    verify_designs();verify_docs()
    before={p.relative_to(ROOT).as_posix():sha(p) for p in public_files()}
    if not args.seal and before!=json.loads(MANIFEST.read_text()):
        raise ValueError("Release differs from the distribution manifest")
    if args.archive:
        verify_originals();run("design.py");run("local_evidence.py")
    if args.public or args.archive:
        for name in ["validate_reference.py","validate_pipeline.py","educators.py","classification_table.py","plot_summary.py"]:run(name)
    after={p.relative_to(ROOT).as_posix():sha(p) for p in public_files()}
    if args.seal:
        MANIFEST.write_text(json.dumps(after,indent=2)+"\n")
    elif after!=before:
        changed=[k for k in sorted(set(after)|set(before)) if after.get(k)!=before.get(k)]
        raise ValueError("Rebuild differs for "+", ".join(changed))
    print("Verified",len(after),"release files, four registered design documents and twelve required reports.")
if __name__=="__main__":main()
