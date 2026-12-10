"""A second implementation of structural counts using SQL on source files."""
import duckdb
from common import SRC,csv,OUT
import pandas as pd

def run():
    db=duckdb.connect()
    for alias,stem in [("raw","source_v320_interaction_messages"),("roles","source_v320_messages_verified_roles"),
                       ("cohort","source_v313_source_cohort"),("links","v322_interaction_repository_pairs")]:
        db.read_parquet(str(SRC/"data/census"/(stem+".parquet"))).create_view(alias)
    db.execute("""
      create view openers as select lower(trim(repository)) repo,pr_number, min(lower(trim(author_id))) opener,min(timestamp) opened
      from raw where source_type='pull_request_body' and pr_number is not null and author_id is not null
        and lower(trim(author_id)) not in ('ghost','unknown','[deleted]','deleted','','none','null','nan','n/a')
      group by 1,2 having count(distinct lower(trim(author_id)))=1;
      create view eligible as select project_key,lower(trim(interaction_repository)) repo,
        bool_and(interaction_repository_strict_eligible) strict from links group by 1,2;
      create view actions as select r.project_key, lower(trim(r.repository)) repo,r.thread_id,r.message_id,
        r.pr_number,r.timestamp,r.primary_program_start, lower(trim(r.author_id)) actor, lower(trim(c.mentee_login)) focal,
        o.opener, r.source_type, r.is_bot, coalesce(e.strict,false) strict
        from roles r join cohort c using(project_key) left join openers o on lower(trim(r.repository))=o.repo
          and r.pr_number=o.pr_number and r.timestamp>=o.opened
        left join eligible e on r.project_key=e.project_key and lower(trim(r.repository))=e.repo
        where r.source_type in ('pull_request_review','review_comment');
      create view placements as select project_key, bool_or(strict) strict_active,
        bool_or(actor<>opener) outgoing, bool_or(strict and actor<>opener) strict_out from actions
        where actor=focal group by 1;
    """)
    sqls={
      "broad_active":"select count(*) from placements",
      "broad_out":"select count(*) from placements where outgoing",
      "strict_active":"select count(*) from placements where strict_active",
      "broad_out_given_strict_active":"select count(*) from placements where strict_active and outgoing",
      "strict_out":"select count(*) from placements where strict_out",
      "received_actions":"select count(*) from actions where focal=opener and actor<>focal and not is_bot and actor not in ('ghost','deleted','[deleted]','unknown')",
      "outgoing_actions":"select count(*) from actions where focal=actor and actor<>opener",
      "focal_review_actions_unknown_owner":"select count(*) from actions where focal=actor and opener is null",
      "first_four_weeks":"select count(distinct project_key) from actions where focal=actor and actor<>opener and timestamp<primary_program_start+interval 28 day",
      "first_eight_weeks":"select count(distinct project_key) from actions where focal=actor and actor<>opener and timestamp<primary_program_start+interval 56 day",
      "stored_focal_reviewer_flag":"select count(*) from roles where is_mentee and is_reviewer and source_type in ('pull_request_review','review_comment')",
      "pooled_broad_outgoing":"select count(distinct a.project_key) from (select distinct e.project_key from eligible e join cohort c on e.project_key=c.project_key join roles r on e.repo=lower(trim(r.repository)) and lower(trim(c.mentee_login))=lower(trim(r.author_id)) and c.program_year=r.program_year join openers o on e.repo=o.repo and r.pr_number=o.pr_number and r.timestamp>=o.opened where r.source_type in ('pull_request_review','review_comment') and lower(trim(r.author_id))<>o.opener) a",
    }
    b=pd.read_csv(OUT/"B-strict-decomposition.csv").iloc[0]
    c=pd.read_csv(OUT/"C-fixed-risk.csv").query("frame=='input_roster'").set_index("to_day_exclusive")
    e=pd.read_csv(OUT/"E-indicators.csv").set_index(["relation","indicator"])
    aud=pd.read_csv(OUT/"audit-capability.csv").set_index(["construct","measure"])
    cap=pd.read_csv(OUT/"B-collection-perspective.csv").query("scope=='broad' and frame=='roster' and evidence=='any_collection'").iloc[0]
    expected=[b.all_n,b.all_y,b.strict_n,b.common_y,b.strict_y,aud.at[("received","rows"),"value"],e.at[("other","any"),"actions"],
              e.at[("all","any"),"actions"]-e.at[("other","any"),"actions"]-e.at[("own","any"),"actions"],
              c.at[28,"positives"],c.at[56,"positives"],e.at[("all","archived_reviewer"),"actions"],cap.union_positive]
    rows=[]
    for (k,q),exp in zip(sqls.items(),expected,strict=True):
        got=db.sql(q).fetchall()[0][0]
        assert got==int(exp),(k,got,exp)
        rows.append(dict(quantity=k,independent_sql=got,python_pipeline=int(exp)))
    csv("independent-reproduction",rows)
    # Include only aggregate source linkage statuses, never names, IDs or comments.
    d=db.sql("""select interaction_repository_status status,interaction_repository_strict_eligible strict,count(*) as pair_rows,
        count(distinct project_key) placements from links group by 1,2 order by pair_rows desc""").df()
    csv("audit-repository-status",d)
    d=db.sql("""select source_type,count(*) as review_actions,count(*) filter(where opener is null) unclassifiable_owner,
        count(*) filter(where actor=focal) focal_actions,count(*) filter(where actor=focal and opener is null) unclassifiable_focal_actions from actions group by 1""").df()
    csv("audit-opener-coverage",d)
if __name__=="__main__":run()

