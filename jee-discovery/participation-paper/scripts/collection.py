"""Paired comparison of archive collection perspectives. Writes aggregate CSVs only."""
from pathlib import Path
import math
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "phase2/scripts"))
from common import REVIEW, load

TABLES = ROOT / "tables"
EVENT = ["project_key", "repo", "pr", "source_type", "message_id"]
PAIR = ["project_key", "pr"]  # pr already contains normalized repository and PR number.
PRIMARY = ["actions", "sessions_60m", "placement_PRs"]
ALL = ["actions", "submitted_reviews", "inline_comments", "sessions_30m", "sessions_60m",
       "sessions_240m", "placement_PR_days", "placement_PRs", "positive_placements"]
SEED = 72811


def publish(name, rows):
    frame = pd.DataFrame(rows)
    assert not (set(frame.columns) & {"project_key", "repo", "pr", "focal", "org", "message_id", "body"})
    TABLES.mkdir(parents=True, exist_ok=True)
    frame.to_csv(TABLES / ("collection-" + name + ".csv"), index=False)


def events_for_targets(co, rc, pair):
    relevant = rc.source_type.isin(REVIEW) & rc.owner.notna() & rc.actor.notna() & rc.actor.ne(rc.owner)
    records = rc.loc[relevant, ["project_key", "focal", "repo", "pr", "actor", "year", "source_type", "message_id", "ts"]].rename(
        columns={"project_key": "source", "focal": "source_focal"})
    target = pair.join(co[["focal", "year"]], on="project_key").rename(columns={"focal": "actor"}).dropna(subset=["actor"])
    hit = records.merge(target[["project_key", "actor", "year", "repo", "strict"]],
                        on=["actor", "year", "repo"], validate="m:m")
    hit["personal"] = hit.project_key.eq(hit.source)
    hit = hit[hit.personal | hit.actor.ne(hit.source_focal)]
    assert not hit[EVENT + ["strict", "ts"]].isna().any().any()
    g = hit.groupby(EVENT, sort=False)
    assert g.ts.nunique().eq(1).all() and g.strict.nunique().eq(1).all()
    events = g.agg(ts=("ts", "first"), personal=("personal", "max"), strict=("strict", "first")).reset_index()
    assert len(events) == 3675 and events.personal.sum() == 3347
    return events


def count_metrics(events, index):
    f = events.sort_values(PAIR + ["ts", "source_type", "message_id"]).copy()
    f["utc_day"] = f.ts.dt.floor("D")
    measures = {"actions": f, "submitted_reviews": f[f.source_type.eq("pull_request_review")],
                "inline_comments": f[f.source_type.eq("review_comment")],
                "placement_PRs": f.drop_duplicates(PAIR), "placement_PR_days": f.drop_duplicates(PAIR + ["utc_day"])}
    delta = f.groupby(PAIR, sort=False).ts.diff()
    for gap in (30, 60, 240):
        measures[f"sessions_{gap}m"] = f[delta.isna() | delta.gt(pd.Timedelta(minutes=gap))]
    counts = pd.DataFrame({name: data.groupby("project_key").size().reindex(index, fill_value=0)
                           for name, data in measures.items()}, index=index)
    counts["positive_placements"] = counts.actions.gt(0).astype(int)
    assert counts.actions.eq(counts.submitted_reviews + counts.inline_comments).all()
    for name in ["sessions_30m", "sessions_60m", "sessions_240m", "placement_PR_days"]:
        assert (counts[name].between(counts.placement_PRs, counts.actions)).all()
    return counts


def boot_ratio(group):
    # group columns A, B, N. Fractions use B units, classification changes use N placements.
    sums = group.to_numpy(dtype=float)
    rng = np.random.default_rng(SEED)
    boot = sums[rng.integers(len(sums), size=(2000, len(sums)))].sum(axis=1)
    def quantiles(num, den):
        keep = den > 0
        if not keep.any():
            return np.nan, np.nan
        return tuple(np.quantile(num[keep] / den[keep], [.025, .975]))
    diff = boot[:, 1] - boot[:, 0]
    return (*quantiles(diff, boot[:, 1]), *quantiles(diff, boot[:, 2]))


def summary(a, b, org, interval=False):
    g = pd.DataFrame({"A": a, "B": b, "N": 1, "org": org}, index=a.index).groupby("org")[["A", "B", "N"]].sum()
    av, bv, n = map(int, g.sum())
    assert n == len(a)
    lo, hi, dlo, dhi = boot_ratio(g) if interval else (np.nan,) * 4
    leave_b = bv - g.B
    leave_diff = bv - av - (g.B - g.A)
    leave_frac = (leave_diff / leave_b.where(leave_b.gt(0))).dropna()
    leave_unit = (leave_diff / (n - g.N).where(g.N.lt(n))).dropna()
    return dict(placements=n, organizations=len(g), A=av, B=bv, net=bv-av,
                positive_A=int(a.gt(0).sum()), positive_B=int(b.gt(0).sum()),
                increased=int(b.gt(a).sum()), decreased=int(b.lt(a).sum()),
                net_fraction_B=(bv-av)/bv if bv else None, fraction_lo=lo, fraction_hi=hi,
                net_per_placement=(bv-av)/n if n else None, per_placement_lo=dlo, per_placement_hi=dhi,
                leave_one_org_fraction_min=leave_frac.min(), leave_one_org_fraction_max=leave_frac.max(),
                leave_one_org_difference_per_placement_min=leave_unit.min(),
                leave_one_org_difference_per_placement_max=leave_unit.max())


def ranks(a, b, label):
    # Sign comparisons are evaluated for unordered pairs; an equal pair in either method is separately coded.
    r_a = a.rank(method="average", ascending=False)
    r_b = b.rank(method="average", ascending=False)
    r_change = (r_a-r_b).abs()
    bounds = min(20, len(a))
    ta = set(a.index[a.ge(a.nlargest(bounds).min())])
    tb = set(b.index[b.ge(b.nlargest(bounds).min())])
    i,j = np.triu_indices(len(a),1)
    sa = np.sign(a.to_numpy()[i]-a.to_numpy()[j])
    sb = np.sign(b.to_numpy()[i]-b.to_numpy()[j])
    return dict(rank_frame=label, placements=len(a), organizations=None, mean_rank_abs_change=r_change.mean(),
                median_abs=r_change.median(), max_abs=r_change.max(), abs_at_least_10=int(r_change.ge(10).sum()),
                rank_increased=int(r_a.gt(r_b).sum()), rank_decreased=int(r_a.lt(r_b).sum()),
                rank_unchanged=int(r_a.eq(r_b).sum()), spearman=r_a.corr(r_b),
                unordered_pairs=len(sa), strict_reversal=int((sa*sb<0).sum()),
                ordered_both=int(((sa!=0)&(sb!=0)).sum()), tie_broken=int(((sa==0)&(sb!=0)).sum()),
                new_tie=int(((sa!=0)&(sb==0)).sum()), both_tied=int(((sa==0)&(sb==0)).sum()),
                top_cutoff_A=int(a.nlargest(bounds).min()), top_cutoff_B=int(b.nlargest(bounds).min()),
                top_A=len(ta), top_B=len(tb), intersection=len(ta&tb), departed=len(ta-tb), entered=len(tb-ta))


def quantify(co, a, b, scope, out):
    for measure in ALL:
        out["metrics"].append(dict(linkage=scope, measure=measure, **summary(a[measure], b[measure], co.org, True)))
    for measure in PRIMARY:
        for t in [1, 2, 5, 10]:
            pos_a, pos_b = a[measure].ge(t).astype(int), b[measure].ge(t).astype(int)
            out["thresholds"].append(dict(linkage=scope, measure=measure, threshold=t, **summary(pos_a,pos_b,co.org,True)))
        for label, idx in [("positive in B", b.index[b[measure].gt(0)]),
                           ("positive in A", a.index[a[measure].gt(0)]), ("full roster", co.index)]:
            record = ranks(a.loc[idx,measure], b.loc[idx,measure], label)
            record["organizations"] = co.loc[idx,"org"].nunique()
            out["ranks"].append(dict(linkage=scope, measure=measure, **record))

    site_size = co.groupby(["org","year"]).org.transform("size")
    repeat = co.focal.notna() & co.focal.duplicated(keep=False)
    earliest = co.dropna(subset="focal").sort_values(["year","project_key"]).drop_duplicates("focal").index
    early = earliest.intersection(b.index[b.actions.gt(0)])
    record = ranks(a.loc[early,"actions"], b.loc[early,"actions"], "earliest placement per known account, positive in B")
    record["organizations"] = co.loc[early,"org"].nunique()
    out["ranks"].append(dict(linkage=scope, measure="actions", **record))
    totals = pd.DataFrame({"focal":co.focal, "org":co.org, "actions":a.actions, "recovered":b.actions-a.actions})
    active_accounts = totals.groupby("focal").actions.sum().loc[lambda s:s>0]
    active_orgs = totals.groupby("org").actions.sum().loc[lambda s:s>0]
    acct_cut = active_accounts.nlargest(math.ceil(.01*len(active_accounts))).min()
    org_cut = active_orgs.nlargest(5).min()
    largest_accts = active_accounts.index[active_accounts.ge(acct_cut)]
    largest_orgs = active_orgs.index[active_orgs.ge(org_cut)]
    groups = [(f"year {year}",co.index[co.year.eq(year)]) for year in sorted(co.year.unique())]
    groups += [("one placement in organization-year",co.index[site_size.eq(1)]),
               ("several placements in organization-year",co.index[site_size.gt(1)]),
               ("earliest per known account",earliest),
               ("B active, A inactive", co.index[b.actions.gt(0) & a.actions.eq(0)]),
               ("A active", co.index[a.actions.gt(0)]),
               ("all placements of repeated known accounts",co.index[repeat]),
               ("known accounts appearing once",co.index[co.focal.notna() & ~repeat]),
               ("unresolved identity",co.index[co.focal.isna()]),
               ("exclude top 1 percent of A-active accounts",co.index[~co.focal.isin(largest_accts)]),
               ("exclude top five A-active organizations",co.index[~co.org.isin(largest_orgs)])]
    for frame,idx in groups:
        for measure in PRIMARY+["positive_placements"]:
            out["subgroups"].append(dict(linkage=scope,frame=frame,measure=measure,
                                         **summary(a.loc[idx,measure],b.loc[idx,measure],co.loc[idx,"org"])))
    for level in ["focal","org"]:
        g=totals.groupby(level)[["actions","recovered"]].sum()
        pos=g[g.recovered.gt(0)].recovered.sort_values(ascending=False)
        out["concentration"].append(dict(linkage=scope,unit="account" if level=="focal" else "organization",
                units_A_positive=int(g.actions.gt(0).sum()),units_recovered=len(pos),actions_recovered=int(pos.sum()),
                largest_recovered=int(pos.iloc[0]),largest_three_recovered=int(pos.iloc[:3].sum()),
                removed_by_A_volume=len(largest_accts) if level=="focal" else len(largest_orgs),
                A_volume_cutoff=acct_cut if level=="focal" else org_cut))


def compare_unit_fractions(a,b,orgs,scope):
    """Paired cluster sensitivity for differences in each metric's omitted share."""
    rows=[]
    cols=["actions", "submitted_reviews", "inline_comments", "sessions_60m", "placement_PRs", "positive_placements"]
    a_org=a[cols].groupby(orgs).sum()
    b_org=b[cols].groupby(orgs).sum().reindex(a_org.index)
    draws=np.random.default_rng(SEED).integers(len(a_org),size=(2000,len(a_org)))
    abase=a_org.to_numpy()[draws].sum(axis=1)
    bpool=b_org.to_numpy()[draws].sum(axis=1)
    fractions=np.divide(bpool-abase,bpool,out=np.full(bpool.shape,np.nan),where=bpool>0)
    observed=(b[cols].sum()-a[cols].sum())/b[cols].sum()
    for i in range(1,len(cols)):
        delta=fractions[:,0]-fractions[:,i]
        lo,hi=np.nanquantile(delta,[.025,.975])
        rows.append(dict(linkage=scope,measure_1="actions",measure_2=cols[i],placements=len(a),organizations=len(a_org),
                         A1=int(a.actions.sum()), B1=int(b.actions.sum()), A2=int(a[cols[i]].sum()), B2=int(b[cols[i]].sum()),
                         omitted_share_difference=observed.iloc[0]-observed.iloc[i],lo=lo,hi=hi,finite_draws=int(np.isfinite(delta).sum())))
    return rows


def ranks_for_accounts(events,co,scope):
    """Pool observed years within account, deduplicating physical actions across assignments."""
    key=["focal","repo","pr","source_type","message_id"]
    f=events.join(co.focal,on="project_key")
    assert f.focal.notna().all()
    physical=f.groupby(key,sort=False).personal.max().reset_index()
    accounts=pd.Index(co.focal.dropna().unique())
    b=physical.groupby("focal").size().reindex(accounts,fill_value=0)
    a=physical[physical.personal].groupby("focal").size().reindex(accounts,fill_value=0)
    rows=[]
    for name,idx in [("B-positive known accounts",b.index[b.gt(0)]),("A-positive known accounts",a.index[a.gt(0)]),
                     ("all known accounts",accounts)]:
        row=ranks(a.loc[idx],b.loc[idx],name)
        row["accounts"]=row.pop("placements")
        del row["organizations"]
        rows.append(dict(linkage=scope,measure="physical actions across observed placements",A=int(a.loc[idx].sum()),
                         B=int(b.loc[idx].sum()),**row))
    return rows


def run():
    co, raw, rc, pair = load()
    events = events_for_targets(co,rc,pair)
    out = {k:[] for k in ["metrics","thresholds","ranks","subgroups","concentration","metric-contrasts","account-ranks"]}
    frozen = pd.read_csv(ROOT.parent/"phase2/tables/B-collection-perspective.csv")
    for scope,f in [("broad",events),("strict",events[events.strict])]:
        a = count_metrics(f[f.personal],co.index)
        b = count_metrics(f,co.index)
        expected = frozen[(frozen.scope==scope)&(frozen.frame=="roster")&(frozen.evidence=="any_collection")].iloc[0]
        for c,prefix in [(a,"base"),(b,"union")]:
            for m,k in [("actions","actions"),("placement_PRs","placement_prs"),("positive_placements","positive")]:
                assert c[m].sum()==expected[f"{prefix}_{k}"]
        quantify(co,a,b,scope,out)
        out["metric-contrasts"].extend(compare_unit_fractions(a,b,co.org,scope))
        out["account-ranks"].extend(ranks_for_accounts(f,co,scope))
    for name,rows in out.items():
        publish(name,rows)

if __name__=="__main__":
    run()
