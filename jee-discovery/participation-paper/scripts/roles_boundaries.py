"""Reconstruct placement-relative role and repository-boundary contrasts without reading message text."""
from pathlib import Path
import math

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PHASE2 = ROOT.parent / "phase2"
DATA = ROOT.parent.parent / "workspace-02" / "data" / "census"
OUT = ROOT / "tables"
REVIEW = ["pull_request_review", "review_comment"]
KEY = "project_key"
PR = ["repo", "pr_number"]
EVENT = [*PR, "source_type", "message_id"]
BAD = {"", "none", "unknown", "null", "nan", "n/a", "[deleted]", "deleted", "ghost"}
ARTIFACT = {"code_url_pull_request_author", "code_url_issue_author", "code_url_commit_author"}


def normalize(series):
    result = series.astype("string").str.lower().str.strip()
    return result.mask(result.isin(BAD))


def read(name, cols):
    return pd.read_parquet(DATA / (name + ".parquet"), columns=cols)


def output(name, records):
    pd.DataFrame(records).to_csv(OUT / ("roles-" + name + ".csv"), index=False,
                                 float_format="%.8g")


def bootstrap(total_by_org, fn):
    """Paired organization draws. Descriptive sensitivity to empirical organization mix."""
    rng = np.random.default_rng(20261212)
    values = total_by_org.to_numpy(dtype=float)
    samples = values[rng.integers(len(values), size=(2000, len(values)))].sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        result = fn(samples.T)
    return np.nanquantile(result, [0.025, 0.975], axis=-1)


def source_and_flag():
    roster = read("source_v313_source_cohort",
                  [KEY, "mentee_login", "program_year", "organization", "identity_source"])
    roster["login"] = normalize(roster.mentee_login)
    roster["artifact"] = roster.identity_source.isin(ARTIFACT)
    roster = roster.set_index(KEY)
    assert roster.index.is_unique
    role = read("source_v320_messages_verified_roles", [KEY, "repository", "pr_number",
                "source_type", "author_id", "is_mentee", "is_bot", "is_reviewer", "primary_role",
                "timestamp", "message_id"])
    role["focal"] = normalize(role.author_id).eq(role[KEY].map(roster.login)).fillna(False)
    assert role.focal.eq(role.is_mentee).all()
    endpoint = role.source_type.isin(REVIEW)
    predicted = endpoint & ~role.focal & ~role.is_bot
    role["formula_mismatch"] = role.is_reviewer.ne(predicted)
    role["primary_mismatch"] = role.is_reviewer.ne(role.primary_role.eq("reviewer"))
    assert not role[["formula_mismatch", "primary_mismatch"]].any().any()
    flags = role.groupby(["source_type", "focal", "is_bot"], as_index=False).agg(
        records=("is_reviewer", "size"), flagged=("is_reviewer", "sum"),
        mismatches=("formula_mismatch", "sum"), primary_mismatches=("primary_mismatch", "sum"))
    output("flag-by-channel", flags)
    e = role.loc[endpoint].copy()
    del role
    e["repo"] = normalize(e.repository)
    assert not e[PR + ["message_id"]].isna().any().any()
    assert not e.duplicated([KEY, *EVENT]).any()
    physical = e.groupby(EVENT).agg(placements=(KEY, "nunique"), focal=("focal", "any"),
                                    flagged=("is_reviewer", "any"), all_flagged=("is_reviewer", "all"),
                                    actors=("author_id", "nunique"))
    assert physical.actors.eq(1).all()
    physical["mixed_flag"] = physical.flagged & ~physical.all_flagged
    physical["shared"] = physical.placements.gt(1)
    # Count unique actions once, even if an action occurs in three placement files.
    output("same-event-roles", physical.groupby(["shared", "focal", "mixed_flag"],
           as_index=False).agg(events=("placements", "size"), placement_records=("placements", "sum")))
    raw = read("source_v320_interaction_messages", ["repository", "pr_number", "source_type",
               "timestamp", "author_id"])
    bodies = raw.loc[raw.source_type.eq("pull_request_body")].copy()
    del raw
    bodies["repo"] = normalize(bodies.repository)
    bodies["opener"] = normalize(bodies.author_id)
    owners = bodies.dropna(subset=[*PR, "opener"]).groupby(PR).agg(
        opener=("opener", "first"), actors=("opener", "nunique"), opened=("timestamp", "min"))
    owners.loc[owners.actors.ne(1), "opener"] = pd.NA
    e = e.merge(owners, on=PR, how="left", validate="m:1")
    e.loc[e.timestamp.lt(e.opened), "opener"] = pd.NA
    e["open_relation"] = "unknown"
    known = e.opener.notna()
    e.loc[known, "open_relation"] = "another account"
    e.loc[e.opener.eq(e[KEY].map(roster.login)).fillna(False), "open_relation"] = "focal account"
    e["outgoing"] = e.focal & e.open_relation.eq("another account")
    output("flag-and-direction", e.groupby(["focal", "is_bot", "open_relation", "source_type"],
           as_index=False).agg(records=("message_id", "size"), flagged=("is_reviewer", "sum"),
                               placements=(KEY, "nunique")))
    active = e[e.focal].copy()
    assert active.open_relation.ne("unknown").all()
    return roster, active


def boundaries(active):
    links = read("v322_project_repository_links", [KEY, "interaction_repository", "repository_role",
                 "repository_status", "strict_eligible", "expanded_eligible", "is_primary"])
    output("link-status", links.groupby(["repository_role", "repository_status", "strict_eligible",
           "expanded_eligible", "is_primary"], as_index=False).size())
    pairs = read("v322_interaction_repository_pairs", [KEY, "interaction_repository",
                 "interaction_repository_strict_eligible"])
    pairs["repo"] = normalize(pairs.interaction_repository)
    groups = pairs.groupby([KEY, "repo"])
    status = groups.interaction_repository_strict_eligible.all().rename("verified").to_frame()
    status["retained"] = True
    links["repo"] = normalize(links.interaction_repository)
    primary = links[links.expanded_eligible & links.is_primary].groupby([KEY, "repo"]).size()
    assert primary.index.isin(status.index).all()
    status["primary"] = status.index.isin(primary.index)
    active = active.join(status, on=[KEY, "repo"], validate="m:1")
    for col in ["verified", "retained", "primary"]:
        active[col] = active[col].eq(True)
    active["all"] = True
    return active


def tally(roster, active):
    p = roster.copy()
    for scope in ["all", "retained", "primary", "verified"]:
        e = active[active[scope]]
        x = e[e.outgoing]
        p[scope + "_actions"] = x.groupby(KEY).size().reindex(p.index, fill_value=0)
        p[scope + "_cross"] = p[scope + "_actions"].gt(0)
        p[scope + "_active"] = p.index.isin(e[KEY])
    p["total_actions"] = active.groupby(KEY).size().reindex(p.index, fill_value=0)
    p["any"] = True
    p["archived_flag"] = p.index.isin(active.loc[active.is_reviewer, KEY])
    for name, channel in zip(["formal", "inline"], REVIEW):
        p[name] = p.index.isin(active.loc[active.outgoing & active.source_type.eq(channel), KEY])
        p[name + "_any"] = p.index.isin(active.loc[active.source_type.eq(channel), KEY])
    p["both"] = p.formal & p.inline
    p["own_only"] = p.all_active & ~p.all_cross
    return p


def indicators(p):
    rows = []
    for frame, mask in [("roster", p["any"]), ("focal endpoint-active", p.all_active)]:
        g = p.loc[mask]
        for label in ["archived_flag", "formal_any", "inline_any", "all_active", "formal",
                      "inline", "both", "all_cross", "own_only"]:
            sums = g.groupby("organization")[[label, "any"]].sum()
            lo, hi = bootstrap(sums, lambda a: a[0] / a[1])
            rows.append(dict(frame=frame, measure=label, placements=len(g), positive=int(g[label].sum()),
                             organizations=len(sums), share=g[label].mean(), lo=lo, hi=hi))
    output("indicators", rows)


def blocks(p):
    yield "all roster", p
    for year, group in p.groupby("program_year"):
        yield str(year), group
    for label, mask in [("artifact identity evidence", p.artifact), ("other identity evidence", ~p.artifact)]:
        yield label, p.loc[mask]
    yield "one earliest roster placement per account", (
        p.sort_values(["program_year", KEY]).drop_duplicates("login"))
    # This reproduces the frozen Phase 2 reference. Its denominator is active at entry.
    yield "one earliest endpoint-active placement per account", (
        p[p.all_active].sort_values(["program_year", KEY]).drop_duplicates("login"))
    for field in ["login", "organization"]:
        volumes = p[p.all_active].groupby(field).total_actions.sum().sort_values(ascending=False)
        cut = volumes.iloc[math.ceil(len(volumes) * .01) - 1]
        highest = volumes[volumes >= cut].index
        yield "exclude top 1% active " + field + " by own and cross endpoint volume", p[~p[field].isin(highest)]


def rates(counts):
    n, y, selected, common, restricted, total = counts
    return np.array([y / n, common / selected, restricted / selected,
                     common / selected - y / n, (restricted - common) / selected,
                     restricted / selected - y / n, restricted / total, y / total])


def compare_boundaries(p):
    rows = []
    volumes = []
    names = ["broad_active_rate", "same_placements_all_repositories", "restricted_active_rate",
             "composition", "within", "total_difference", "restricted_fixed_frame_rate", "broad_fixed_frame_rate"]
    for label, g in blocks(p):
        for scope in ["retained", "primary", "verified"]:
            columns = ["all_active", "all_cross", scope + "_active", "common", scope + "_cross", "any"]
            g = g.assign(common=g[scope + "_active"] & g.all_cross)
            counts = g.groupby("organization")[columns].sum()
            point = rates(counts.sum().to_numpy(dtype=float))
            # For the active estimands, mirror the frozen Phase 2 bootstrap:
            # only organizations represented in that specific broad active set.
            ga = g[g.all_active]
            active_counts = ga.groupby("organization")[columns].sum()
            low, high = bootstrap(active_counts, rates)
            l2, h2 = bootstrap(counts, rates)
            low[6:], high[6:] = l2[6:], h2[6:]
            a = g[scope + "_actions"]
            selected = g.loc[g[scope + "_active"]]
            volumes.append(dict(population=label, scope=scope, frame_placements=len(g),
                                broad_active=len(ga), broad_accounts=ga.login.nunique(),
                                broad_organizations=ga.organization.nunique(),
                                selected_active=len(selected), broad_cross=int(ga.all_cross.sum()),
                                selected_cross_broad=int(selected.all_cross.sum()),
                                restricted_cross=int(g[scope + "_cross"].sum()),
                                broad_actions=int(ga.all_actions.sum()),
                                selected_actions_broad=int(selected.all_actions.sum()),
                                restricted_actions=int(a.sum())))
            for i, metric in enumerate(names):
                rows.append(dict(scope=scope, population=label, metric=metric,
                                 roster_or_selected=len(g), broad_active=int(g.all_active.sum()),
                                 broad_cross=int(g.all_cross.sum()), retained_active=int(g[scope+"_active"].sum()),
                                 retained_cross_all_repos=int(g.common.sum()), restricted_cross=int(g[scope+"_cross"].sum()),
                                 original_cross_actions=int(g.all_actions.sum()), restricted_cross_actions=int(a.sum()),
                                 broad_active_organizations=len(active_counts), frame_organizations=len(counts),
                                 estimate=point[i], lo=low[i], hi=high[i]))
    output("boundary-sensitivity", rows)
    output("boundary-counts", volumes)
    primary = pd.DataFrame(rows)
    base = primary[(primary.scope == "verified") & (primary.population == "all roster")]
    assert (base.broad_active.eq(689) & base.broad_cross.eq(229) & base.retained_active.eq(377)
            & base.retained_cross_all_repos.eq(106) & base.restricted_cross.eq(85)).all()
    frozen = pd.read_csv(PHASE2 / "tables/B-strict-decomposition.csv")
    historical = frozen.loc[frozen.scope.eq("all"), ["estimate", "lo", "hi"]].to_numpy()
    assert np.allclose(base.iloc[:6][["estimate", "lo", "hi"]].to_numpy(), historical)
    return primary


def main():
    OUT.mkdir(exist_ok=True)
    roster, active = source_and_flag()
    p = tally(roster, boundaries(active))
    assert len(p) == 1482 and len(active) == 18041 and p.all_actions.sum() == 3347
    indicators(p)
    compare_boundaries(p)


if __name__ == "__main__":
    main()
