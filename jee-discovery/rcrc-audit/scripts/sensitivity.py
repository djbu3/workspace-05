"""Paired site-composition sensitivity and bounded original-episode classification from existing traces."""
import argparse

import numpy as np
import pandas as pd

from cutoffs import BASE, DEFAULT_PRIVATE, DAYS, MEASURES

def run(private):
    frame=pd.read_parquet(private/"request-frame.parquet").set_index("anchor_id")
    data=pd.read_parquet(private/"cutoff-evidence.parquet")
    d=data[data.horizon.eq("30d")].set_index("anchor_id")
    f=frame.loc[d.index]
    lo=f.episode_retrospective_lower
    hi=f.episode_retrospective_upper_exclusive
    rows=[]
    for name in MEASURES:
        t=pd.to_datetime(d[name+"_first"],utc=True)
        # t is present only for events in the 30-day risk window.
        definite=t.notna() & t.le(lo)
        possible=t.notna() & (hi.isna() | t.lt(hi))
        assert (definite<=possible).all()
        rows.append(dict(metric=name,n=len(d),definitely_present=int(definite.sum()),
                         possibly_present=int(possible.sum()),classification_unidentified=int((possible&~definite).sum())))
    pd.DataFrame(rows).to_csv(BASE/"tables/prefix-episode-flag-sensitivity.csv",index=False)
    base=data[data.horizon.eq("1d")].set_index("anchor_id")
    metrics=MEASURES+["attempt_evidence","no_targeted_disposition_evidence"]
    rows=[]
    for day in DAYS:
        cur=data[data.horizon.eq(str(day)+"d")].set_index("anchor_id")
        prev=base.loc[cur.index]
        groups=cur[metrics].assign(site=cur.repo,n=1).groupby("site").sum()
        dif=(cur[metrics]-prev[metrics]).assign(site=cur.repo,n=1).groupby("site").sum()
        # Resample repositories, retain whole clusters and all horizons of each sampled request.
        rng=np.random.default_rng(53786869)
        w=rng.multinomial(len(groups),np.ones(len(groups))/len(groups),size=2000)
        den=w@groups.n.to_numpy()
        for g,kind in [(groups,"present"),(dif,"paired_difference_from_day1")]:
            sim=(w@g[metrics].to_numpy())/den[:,None]
            quant=np.quantile(sim,[.025,.975],axis=0)
            for j,name in enumerate(metrics):
                rows.append(dict(day=day,quantity=kind,measure=name,requests=len(cur),repositories=len(groups),
                    count_or_net_change=int(g[name].sum()),fraction=g[name].sum()/len(cur),
                    repository_sensitivity_low=quant[0,j],repository_sensitivity_high=quant[1,j]))
    pd.DataFrame(rows).to_csv(BASE/"tables/prefix-window-sensitivity.csv",index=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--private",type=type(DEFAULT_PRIVATE),default=DEFAULT_PRIVATE)
    run(p.parse_args().private)
