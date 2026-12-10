"""Public aggregate checks (stdlib). --source DIR verifies inputs; --rerun regenerates in a temporary tree."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

PAPER = Path(__file__).resolve().parents[1]
USED_SOURCE = """source_v313_source_cohort source_v320_interaction_messages
source_v320_messages_verified_roles source_v320_interaction_threads
v322_interaction_repository_pairs v322_project_repository_links""".split()
SNAPSHOT = "73e363258fe856f87ef5f8510ea2a96c6c3e498202b15612895fcf4ad55218d1"
SENSITIVE_COLUMNS = set("""author_id author_login actor project_key focal mentee_id mentee_login organization
repository repo pr pr_number message_id body url student_name text timestamp thread_id""".split())


def require(test, description):
    if not test:
        raise ValueError(description)


def table(folder, name):
    with (folder / (name + ".csv")).open(newline="", encoding="utf-8") as src:
        return list(csv.DictReader(src))


def only(rows, **values):
    selected = [r for r in rows if all(r.get(k) == v for k, v in values.items())]
    require(len(selected) == 1, "Expected one cell for " + str(values))
    return selected[0]


def snapshot(directory):
    digest = hashlib.sha256()
    for path in sorted(directory.glob("*.csv")):
        digest.update(path.name.encode() + b"\0" + path.read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return digest.hexdigest()


def public_files():
    require(snapshot(PAPER / "tables") == SNAPSHOT, "Aggregate CSVs differ from the checked release")
    for p in PAPER.rglob("*"):
        if "__pycache__" in p.parts:
            continue
        require(not p.is_symlink(), "Unexpected symlink in public file set")
        if not p.is_file():
            continue
        require(p.suffix.lower() in {".csv", ".py", ".pdf", ".md", ".svg", ".png", ".html", ".txt",
                                    ".bib", ".tex", ".json", ".docx", ".css"}, "Unexpected file type " + p.suffix)
        if p.suffix == ".csv":
            require(p.parent == PAPER / "tables", "Unexpected CSV outside aggregate tables")
            with p.open(newline="", encoding="utf-8") as src:
                keys = next(csv.reader(src))
            role_boolean = {"focal"} if p.name in {"roles-flag-by-channel.csv", "roles-flag-and-direction.csv",
                                                  "roles-same-event-roles.csv"} else set()
            require(not ((SENSITIVE_COLUMNS - role_boolean) & set(keys)), "Record-level field in public CSV")
        if p.suffix in {".md", ".py", ".html", ".csv", ".svg", ".txt", ".json"}:
            text = p.read_text()
            require(not re.search(r"(?:gh[pousr]_|github_pat_|AKIA)[A-Za-z0-9_]{12,}", text),
                    "Possible credential signature in a public artifact")


def aggregate_checks():
    outputs = PAPER / "tables"
    p2 = PAPER.parent / "phase2" / "tables"
    p3 = PAPER.parent / "phase3" / "tables"
    roles = table(outputs, "roles-indicators")
    flags = table(outputs, "roles-flag-by-channel")
    frozen_roles = table(p2, "E-indicators")
    for name, rel, indicator in [("all_active", "all", "any"), ("all_cross", "other", "any"),
                                  ("archived_flag", "all", "archived_reviewer")]:
        old = only(frozen_roles, relation=rel, indicator=indicator)
        new = only(roles, frame="focal endpoint-active", measure=name)
        require(new["positive"] == old["placements"], "Role count mismatch for " + name)
    require(sum(int(r["mismatches"]) + int(r["primary_mismatches"]) for r in flags) == 0,
            "Nonzero role-equivalence mismatch")
    require(sum(int(r["records"]) for r in flags) == 267689, "Role-table size")
    metrics = table(outputs, "collection-metrics")
    frozen_capture = table(p2, "B-collection-perspective")
    boundaries = table(outputs, "roles-boundary-counts")
    for scope, boundary in [("broad", "retained"), ("strict", "verified")]:
        old = only(frozen_capture, scope=scope, frame="roster", evidence="any_collection")
        bound = only(boundaries, population="all roster", scope=boundary)
        for measure, old_key in [("actions", "actions"), ("placement_PRs", "placement_prs"),
                                 ("positive_placements", "positive")]:
            r = only(metrics, linkage=scope, measure=measure)
            require((r["A"], r["B"]) == (old["base_"+old_key], old["union_"+old_key]), "Phase 2 collection counts")
            require(r["placements"] == bound["frame_placements"], "Invalid placement denominator")
        actions = only(metrics, linkage=scope, measure="actions")
        require(actions["A"] == bound["restricted_actions"] and actions["positive_A"] == bound["restricted_cross"],
                "Role and collection analyses disagree")
        for key in ["A", "B"]:
            channels = [only(metrics, linkage=scope, measure=m) for m in ("submitted_reviews", "inline_comments")]
            require(int(actions[key]) == sum(int(c[key]) for c in channels), "Endpoint totals")
            ordered = ["positive_placements", "placement_PRs", "sessions_240m", "sessions_60m", "sessions_30m", "actions"]
            counts = [int(only(metrics, linkage=scope, measure=m)[key]) for m in ordered]
            require(counts == sorted(counts), "Implausible hierarchy of unit counts")
    frozen_ab = only(table(p3, "ab-comparison"), frame="full_roster", metric="B_actions_missing_in_A")
    a = only(metrics, linkage="broad", measure="actions")
    require((a["net"], a["B"]) == (frozen_ab["numerator"], frozen_ab["denominator"]), "Phase 3 action comparison")
    loc = only(table(outputs, "omission-location"), in_thread_inventory="False", in_raw_pr="False", in_raw_event="False")
    require((loc["recovered_actions"],loc["affected_placements"]) == (a["net"],a["increased"]), "SQL omission-location check")
    thresholds = table(outputs, "collection-thresholds")
    for r in thresholds:
        require(int(r["net"]) == int(r["B"]) - int(r["A"]), "Threshold arithmetic")
    for filename, unit in [("collection-ranks", "placements"), ("collection-account-ranks", "accounts")]:
        for r in table(outputs, filename):
            n = int(r[unit])
            comparable = sum(int(r[k]) for k in ["ordered_both", "tie_broken", "new_tie", "both_tied"])
            require(comparable == math.comb(n, 2) == int(r["unordered_pairs"]), "Rank and tie partition")
    print("Cross-script totals, rank partitions and frozen Phase 2/3 aggregate checks passed.")


def source_hashes(archive):
    rows = json.loads((archive / "provenance/source_checksums.json").read_text())["files"]
    inventory = {r["path"]: r for r in rows}
    for name in USED_SOURCE:
        key = "data/census/" + name + ".parquet"
        p = archive / key
        with p.open("rb") as data:
            require(p.stat().st_size == inventory[key]["bytes"] and
                    hashlib.file_digest(data, "sha256").hexdigest() == inventory[key]["sha256"],
                    "Transfer digest mismatch for " + name)
    print("All six source Parquet files match transfer byte counts and SHA-256.")


def rerun(archive):
    with tempfile.TemporaryDirectory(prefix="review-measurement-") as tmp:
        base = Path(tmp)
        root = base / "jee-discovery"
        target = root / PAPER.name
        (base / "workspace-02").symlink_to(archive.resolve(), target_is_directory=True)
        (target / "scripts").mkdir(parents=True)
        for relative in ["scripts/common.py", "tables/B-collection-perspective.csv",
                         "tables/B-strict-decomposition.csv", "protocol/spec.json"]:
            path = Path("phase2") / relative
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PAPER.parent / path, root / path)
        for script in ["roles_boundaries.py", "collection.py", "locate_omissions.py"]:
            dst = target / "scripts" / script
            shutil.copyfile(PAPER / "scripts" / script, dst)
            subprocess.run([sys.executable, "-B", str(dst)], cwd=target, check=True)
        require(snapshot(target / "tables") == SNAPSHOT, "Fresh aggregate tables differ")
    print("Fresh runs of all three analysis scripts reproduced the 15 released tables, normalizing line endings.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="authorized workspace-02 checkout (offline)")
    parser.add_argument("--rerun", action="store_true", help="regenerate tables using the current Python analysis environment")
    options = parser.parse_args()
    if options.rerun and not options.source:
        parser.error("--rerun requires --source")
    public_files()
    aggregate_checks()
    if options.source:
        source_hashes(options.source)
    if options.rerun:
        rerun(options.source)
