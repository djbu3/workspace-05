"""Build the portable aggregate-only replication ZIP from the curated release files."""
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
def main():
    folder=ROOT/"reproducibility"
    names=[p for p in sorted(folder.rglob("*")) if p.is_file() and "__pycache__" not in p.parts]
    assert all(p.suffix.lower() in {".py",".csv",".txt",".md",".json"} and not p.is_symlink() for p in names)
    with ZipFile(ROOT/"supplement/Replication-package.zip","w") as z:
        for path in names:
            record=ZipInfo(str(path.relative_to(folder)),(2026,12,11,0,0,0))
            record.compress_type=ZIP_DEFLATED
            record.external_attr=0o100644 << 16
            z.writestr(record,path.read_bytes())
    print("Packaged",len(names),"files.")
if __name__=="__main__":
    main()
