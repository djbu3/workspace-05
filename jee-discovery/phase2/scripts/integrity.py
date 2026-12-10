"""Verify the source, parse archive inventories, and detect changes to phase 1."""
from collections import Counter
from pathlib import Path
import ast
import csv
import hashlib
import json
import subprocess
import sys

import pyarrow.parquet as pq
from PIL import Image
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT.parent
SRC = OLD.parent / "workspace-02"
TABLES = ROOT / "tables"


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def phase_one():
    skip={".venv","phase2","__pycache__",".git"}
    return {str(p.relative_to(OLD)):digest(p) for p in OLD.rglob("*")
            if p.is_file() and not skip.intersection(p.relative_to(OLD).parts)}


def write_once(path,value):
    if path.exists():
        if json.loads(path.read_text())!=value:
            raise RuntimeError(f"Frozen receipt mismatch for {path.name}")
    else:
        with path.open("x") as f:
            json.dump(value,f,indent=2)


if __name__=="__main__":
    write_once(ROOT/"protocol"/"phase1-digests.json",phase_one())
    tracked=subprocess.check_output(["git","-C",str(SRC),"ls-files","-z"]).decode().strip("\0").split("\0")
    manifest={x["path"]:x for x in json.loads((SRC/"provenance/source_checksums.json").read_text())["files"]}
    archived=json.loads((OLD/"outputs/repository-inventory.json").read_text())
    inv={v["path"]:v for v in archived}
    assert set(tracked)==set(inv)
    csv.field_size_limit(2**30)
    audit=[]
    schema=[]
    format_pairs=[]
    for name in tracked:
        p=SRC/name
        size=p.stat().st_size
        row=dict(path=name,bytes=size,sha256=digest(p))
        assert size==inv[name]["bytes"]
        if name in manifest:
            assert size==manifest[name]["bytes"] and row["sha256"]==manifest[name]["sha256"]
            if p.suffix==".parquet":
                t=pq.ParquetFile(p)
                row["rows"]=t.metadata.num_rows
                schema.extend(dict(file=name,field=f.name,type=str(f.type)) for f in t.schema_arrow)
            elif p.suffix==".csv":
                twin=pq.ParquetFile(p.with_suffix(".parquet"))
                with p.open(encoding="utf-8-sig",newline="") as stream:
                    reader=csv.reader(stream);header=next(reader);count=0
                    for record in reader:
                        assert len(record)==len(header), name
                        count+=1
                assert count==twin.metadata.num_rows and header==twin.schema_arrow.names,name
                row["rows"]=count
                format_pairs.append(dict(source=name,rows_csv=count,rows_parquet=twin.metadata.num_rows,matching_ordered_columns=len(header)))
            object_name="HEAD:"+name
            object_bytes=int(subprocess.check_output(["git","-C",str(SRC),"cat-file","-s",object_name]))
            if object_bytes<220 and object_bytes!=size:
                pointer=subprocess.check_output(["git","-C",str(SRC),"cat-file","-p",object_name],text=True).splitlines()
                assert "oid sha256:"+row["sha256"] in pointer and "size "+str(size) in pointer,name
        elif p.suffix==".csv":
            with p.open(encoding="utf-8-sig",newline="") as f:
                rdr=csv.reader(f);cols=next(rdr)
                count=0
                for vals in rdr:
                    assert len(vals)==len(cols)
                    count+=1
            row["rows"]=count
            assert count==inv[name]["rows"]
            schema.extend(dict(file=name,field=k,type="CSV") for k in cols)
        elif p.suffix==".jsonl":
            count=0
            fields=set()
            for line in p.open():
                fields.update(json.loads(line));count+=1
            row["rows"]=count
            assert count==inv[name]["rows"]
            schema.extend(dict(file=name,field=k,type="JSONL") for k in sorted(fields))
        elif p.suffix==".json":
            json.loads(p.read_text())
        elif p.suffix==".py":
            ast.parse(p.read_text(encoding="utf-8-sig"))
        elif p.suffix==".pdf":
            for page in PdfReader(p).pages: page.extract_text()
        elif p.suffix==".png":
            with Image.open(p) as im: im.verify()
        else:
            p.read_text(encoding="utf-8-sig")
        audit.append(row)
    for name,rows in [("file-audit",audit),("field-inventory",schema),("source-format-audit",format_pairs)]:
        with (TABLES/(name+".csv")).open("w",newline="") as out:
            keys=list(dict.fromkeys(k for row in rows for k in row))
            wr=csv.DictWriter(out,fieldnames=keys);wr.writeheader();wr.writerows(rows)
    print(f"{len(tracked)} tracked files, {len(manifest)} source checksums and the frozen phase-1 files verified")
