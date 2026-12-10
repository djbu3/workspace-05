"""Reproduce aggregate outputs and check that the archived phase-one research is unchanged."""
import argparse
from datetime import datetime,timezone
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
import json
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
SCRIPTS=ROOT/"scripts"
def cmd(name,*args):
    subprocess.run([sys.executable,"-B",str(SCRIPTS/name),*args],check=True,cwd=ROOT)
def digest(p):return sha256(p.read_bytes()).hexdigest()
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--refresh-references",action="store_true",help="Recheck bibliographic metadata only, using public Crossref.")
    args=parser.parse_args()
    cmd("integrity.py")
    if args.refresh_references:cmd("bibliography.py")
    cmd("literature_matrix.py")
    cmd("run.py","all")
    for script in ["supplement.py","capture.py","linkage_sensitivity.py","uptake.py","request_comparison.py","check_sql.py","figures.py"]:
        cmd(script)
    cmd("integrity.py")
    manifest={"source_commit":subprocess.check_output(["git","-C",str(ROOT.parent.parent/"workspace-02"),"rev-parse","HEAD"],text=True).strip(),
              "completed_utc":datetime.now(timezone.utc).isoformat(),"python":sys.version.split()[0],
              "dependencies":{p:version(p) for p in ["pandas","numpy","pyarrow","scipy","matplotlib","duckdb","Pillow","pypdf"]},
              "aggregate_sha256":{f.name:digest(f) for f in sorted((ROOT/"tables").glob("*.csv"))}}
    (ROOT/"tables/reproduction.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print("Verified",len(manifest["aggregate_sha256"]),"aggregate and audit tables.")
if __name__=="__main__":main()
