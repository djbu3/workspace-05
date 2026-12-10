"""Commit to the private evaluation draw and model outputs without releasing cases."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def receipt(directory, phase3_key):
    files = {name: directory / name for name in (
        "pilot-key.csv", "pilot-predictions.csv", "evaluation-key.csv", "evaluation-predictions.csv"
    )}
    for label, count in (("pilot", 24), ("evaluation", 497)):
        case_sets = []
        for kind in ("key", "predictions"):
            with files[f"{label}-{kind}.csv"].open(newline="") as stream:
                rows = list(csv.DictReader(stream))
            ids = {row["case"] for row in rows}
            if len(rows) != count or len(ids) != count:
                raise ValueError("Unexpected or duplicate case")
            case_sets.append(ids)
        if case_sets[0] != case_sets[1]:
            raise ValueError("Scores do not match the sample")
    files["original-phase3-annotation-key"] = phase3_key
    return {"base_commit": "005283d323b077f4e16d246d486b9efef7efbf9c",
            "evaluation_actions": 497, "separate_pilot_actions": 24,
            "sha256": {key: digest(value) for key, value in files.items()}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("private_directory", type=Path)
    parser.add_argument("--original-key", type=Path, default=ROOT.parent.parent / "jee-phase3-private/annotation-key.csv")
    args = parser.parse_args()
    result = receipt(args.private_directory, args.original_key)
    for filename in ("benchmark-lock.json", "diagnostic-lock.json"):
        for name, value in json.loads((ROOT / filename).read_text())["sha256"].items():
            if digest(ROOT / name) != value:
                raise ValueError("Specification digest differs for " + name)
    sealed = ROOT / "tables/pre-rating-receipt.json"
    if sealed.exists():
        if json.loads(sealed.read_text()) != result:
            raise ValueError("Private draw or scores differ from the frozen receipt")
    else:
        with sealed.open("x") as stream:
            stream.write(json.dumps(result, indent=2) + "\n")
    print("All specification, sample and prediction digests match.")
