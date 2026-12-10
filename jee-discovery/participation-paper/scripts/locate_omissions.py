"""Cross-check pooled events via SQL and locate the acquisition layer of observed omissions."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import duckdb

PAPER = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = PAPER.parents[1] / "workspace-02"
FILES = {
    "cohort": "source_v313_source_cohort",
    "roles": "source_v320_messages_verified_roles",
    "raw": "source_v320_interaction_messages",
    "threads": "source_v320_interaction_threads",
    "links": "v322_interaction_repository_pairs",
}


def main(archive):
    db = duckdb.connect()
    manifest = json.loads((archive / "provenance/source_checksums.json").read_text())
    digests = {r["path"]: r["sha256"] for r in manifest["files"]}
    for alias, name in FILES.items():
        rel = f"data/census/{name}.parquet"
        path = archive / rel
        with path.open("rb") as stream:
            assert hashlib.file_digest(stream, "sha256").hexdigest() == digests[rel], name
        db.read_parquet(str(path)).create_view(alias)
    db.execute("""
        create macro norm(s) as lower(trim(s));
        create view opener as
        select norm(repository) repo, pr_number, min(norm(author_id)) opener, min(timestamp) opened
        from raw where source_type='pull_request_body' and pr_number is not null
          and norm(author_id) not in ('','ghost','[deleted]','deleted','unknown','nan','none','n/a','null')
        group by 1,2 having count(distinct norm(author_id))=1;
        create view allowed as select distinct project_key, norm(interaction_repository) repo from links;
        create view clock as select distinct program_year, primary_program_start, primary_program_end from roles;
        create table offers as
        select t.project_key, e.repo,r.pr_number,r.source_type,r.message_id,r.timestamp,
            norm(r.author_id) actor, r.project_key=t.project_key personal, t.program_year,
            rc.primary_program_start,rc.primary_program_end
        from allowed e join cohort t using(project_key) join clock rc using(program_year)
          join roles r on norm(r.repository)=e.repo and r.program_year=t.program_year
              and norm(r.author_id)=norm(t.mentee_login)
          join opener o on o.repo=e.repo and o.pr_number=r.pr_number and r.timestamp>=o.opened
        where r.source_type in ('pull_request_review','review_comment') and o.opener<>norm(r.author_id)
          and (r.project_key=t.project_key or norm(r.mentee_id)<>norm(r.author_id));
        create table matched as select project_key,repo,pr_number,source_type,message_id,
            bool_or(personal) personal, count(distinct timestamp) timestamps,
            bool_and(timestamp between primary_program_start and primary_program_end) within_window
        from offers group by 1,2,3,4,5;
        create view pooled_only as select * from matched where not personal;
        create view raw_prs as select distinct project_key,norm(repository) repo,pr_number
            from raw where pr_number is not null;
        create view inventory as select distinct project_key,norm(repository) repo,pr_number
            from threads where pr_number is not null;
        create view raw_events as select distinct project_key,norm(repository) repo,
            pr_number,source_type,message_id from raw;
        create view location as
        select p.*, r.project_key is not null in_raw_pr, i.project_key is not null in_thread_inventory,
            x.project_key is not null in_raw_event
        from pooled_only p left join raw_prs r using(project_key,repo,pr_number)
          left join inventory i using(project_key,repo,pr_number)
          left join raw_events x using(project_key,repo,pr_number,source_type,message_id);
    """)
    # Compare the copies of each retained physical endpoint in all role records, including
    # those excluded from the target joins. A conflicting author must remain detectable.
    conflicts = db.sql("""
        select count(*) from (
            select r.source_type,r.message_id
            from roles r semi join matched m using(source_type,message_id)
            group by 1,2 having count(distinct struct_pack(
                login:=norm(r.author_id), repo:=norm(r.repository), pr:=r.pr_number, time:=r.timestamp))<>1)
    """).fetchall()[0][0]
    assert db.sql("select count(*) from clock").fetchall()[0][0] == 3
    assert db.sql("select count_if(not within_window or timestamps<>1) from matched").fetchall()[0][0] == 0
    assert conflicts == 0
    grouped = db.sql("""
        select personal, count(*) actions, count(distinct (project_key,repo,pr_number)) placement_prs,
            count(distinct project_key) placements from matched group by 1 order by 1
    """).fetchall()
    counts = db.sql("""
        select count(*),count(distinct (project_key,repo,pr_number)),count(distinct project_key) from matched
    """).fetchall()[0]
    assert grouped[0][1] == 328 and grouped[1][1:] == (3347,1078,229)
    assert counts == (3675,1148,236)
    rows = db.sql("""
        select in_thread_inventory, in_raw_pr, in_raw_event, count(*) recovered_actions,
               count(distinct (project_key,repo,pr_number)) affected_placement_prs,
               count(distinct project_key) affected_placements
        from location group by 1,2,3 order by 1,2,3
    """)
    out = PAPER / "tables"
    out.mkdir(exist_ok=True)
    with (out / "omission-location.csv").open("w",newline="") as fp:
        writer = csv.writer(fp, lineterminator="\n")
        writer.writerow([c[0] for c in rows.description])
        writer.writerows(rows.fetchall())
    print("SQL checked",counts,"and",grouped[0][1],"recovered placement-actions.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    main(parser.parse_args().source)
