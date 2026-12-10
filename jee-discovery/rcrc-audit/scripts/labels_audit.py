"""Audit the historical annotation stages. Only cross-archive aggregates leave memory."""
import argparse
import csv
import json
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ARCHIVE = ROOT.parents[1] / "workspace-02"
STAGES = ("primary", "audit", "adjudicated", "final")
EVENTS = ("uptake", "revision", "renewed_response", "human_verification", "approval",
          "evaluative_closure", "administrative_completion", "residual_work_transfer")
DAYS = (1, 3, 7, 14, 30)
DAY_NS = 86400 * 10**9


def load_rows(paths):
    rows = []
    for path in sorted(paths):
        with path.open(encoding="utf-8-sig", newline="") as handle:
            if path.suffix == ".csv":
                rows.extend(csv.DictReader(handle))
            else:
                rows.extend(json.loads(line) for line in handle if line.strip())
    return rows


def yes(value):
    return str(value).lower() in ("true", "1")


def ids(row, event, name):
    return frozenset(json.loads(row[event + "__" + name] or "[]"))


def signature(row):
    fields = ["same_target_assessable", "unresolved_named_condition_at_end"]
    fields += [e + "__" + s for e in EVENTS for s in ("present", "first_local_id")]
    return tuple(row[k] for k in fields)


def index(rows, key):
    by_id = {r[key]: r for r in rows}
    if len(by_id) != len(rows):
        raise ValueError("Duplicate keys in a unique-key table")
    return by_id


def values(rows, column):
    return {r[column] for r in rows if column in r and r[column]}


def audit_inventory(root):
    paths = defaultdict(list)
    for f in sorted(root.rglob("*")):
        if f.suffix not in (".csv", ".jsonl"):
            continue
        name = f.parent if f.name.startswith("part-") else f.with_suffix("")
        paths[str(name.relative_to(root))].append(f)
    groups = {name: load_rows(files) for name, files in paths.items()}
    req = groups["rq3-request/v2.0.0/request_anchors"]
    req_ids = values(req, "anchor_id")
    req_episodes = values(req, "episode_id")
    audit = []
    for name, rows in groups.items():
        receipt = paths[name][0].parent / "README.json"
        expected = json.loads(receipt.read_text()).get("exported_rows") if receipt.exists() else None
        if expected is not None and expected != len(rows):
            raise ValueError("Exported row count mismatch in " + name)
        anchors = values(rows, "anchor_id")
        episodes = values(rows, "episode_id")
        audit.append(dict(table=name, files=len(paths[name]), rows=len(rows), fields=len(rows[0]),
                          receipt_exported_rows=expected, unique_anchor_ids=len(anchors),
                          in_request_frame_anchor_ids=len(anchors & req_ids), unique_episode_ids=len(episodes),
                          in_request_frame_episode_ids=len(episodes & req_episodes)))
    return groups, audit


def pair_comparisons(stages):
    output = []
    for left, right in combinations(STAGES, 2):
        a, b = stages[left], stages[right]
        overlap = sorted(a.keys() & b.keys())
        for field in (*EVENTS, "same_target_assessable", "unresolved_named_condition_at_end"):
            k = field + "__present" if field in EVENTS else field
            counts = Counter()
            for aid in overlap:
                ar, br = a[aid], b[aid]
                x, y = yes(ar[k]), yes(br[k])
                counts[x, y] += 1
                if not (field in EVENTS and x and y):
                    continue
                first = field + "__first_local_id"
                counts["same_first"] += bool(ar[first]) and ar[first] == br[first]
                ae = ids(ar, field, "evidence_local_ids")
                be = ids(br, field, "evidence_local_ids")
                counts["same_evidence"] += bool(ae) and ae == be
                counts["overlap_evidence"] += bool(ae & be)
                al = ids(ar, field, "linked_request_local_ids")
                bl = ids(br, field, "linked_request_local_ids")
                counts["same_link"] += bool(al) and al == bl
            both = counts[True, True]
            neither = counts[False, False]
            a_only, b_only = counts[True, False], counts[False, True]
            n = len(overlap)
            p = (both + neither) / n
            chance = ((both + a_only) * (both + b_only) + (neither + a_only) * (neither + b_only)) / n**2
            row = dict(left=left, right=right, field=field, matched=n, both_yes=both, left_only=a_only,
                       right_only=b_only, both_no=neither, agreement=p,
                       positive_agreement=(2*both)/(2*both+a_only+b_only) if both+a_only+b_only else None,
                       kappa=(p-chance)/(1-chance) if chance != 1 else None)
            for col in ("same_first", "same_evidence", "overlap_evidence", "same_link"):
                row[col + "_among_both_yes"] = counts[col] if field in EVENTS else None
            output.append(row)
    return output


def confidence_rows(stages):
    rows = []
    for stage, cases in stages.items():
        for field in ("overall", *EVENTS):
            groups = defaultdict(list)
            if field == "overall":
                groups["all"] = [float(r["overall_confidence"]) for r in cases.values()]
            else:
                for r in cases.values():
                    key = "positive" if yes(r[field + "__present"]) else "negative"
                    groups[key].append(float(r[field + "__confidence"]))
            for group, vals in groups.items():
                v = np.asarray(vals)
                assert np.isfinite(v).all() and v.min() >= 0 and v.max() <= 1
                rows.append(dict(stage=stage, field=field, group=group, n=len(v),
                                 min=v.min(), q25=np.quantile(v,.25), median=np.median(v),
                                 q75=np.quantile(v,.75), max=v.max(), mean=v.mean(),
                                 below_0_8=int((v<.8).sum()), at_least_0_95=int((v>=.95).sum())))
    return rows


def build_packet_maps(base, anchors, project_keys, source="source_v320_interaction_messages"):
    # Mirror the archival E-ID ordering, with exact project, repository and thread binding.
    cols = ["project_key","repository","thread_id","message_id","timestamp"]
    raw = pd.read_parquet(base/"data/census"/(source+".parquet"), columns=cols)
    keys = cols[:3]
    raw["ns"] = raw.timestamp.astype("datetime64[ns, UTC]").astype("int64")
    a = pd.DataFrame(anchors).merge(pd.DataFrame(project_keys), on="episode_id", validate="many_to_one")
    source_requests=raw.loc[raw.message_id.isin(a.request_message_id),cols]
    a = a.merge(source_requests, left_on=["project_key","request_message_id"],
                right_on=["project_key","message_id"], suffixes=("","_src"))
    assert len(a) == len(anchors) and a.anchor_id.nunique() == len(anchors)
    assert (pd.to_datetime(a.request_timestamp, utc=True) == a.timestamp).all()
    raw = raw.merge(a[keys].drop_duplicates(), on=keys, validate="many_to_one")
    raw = raw.sort_values([*keys,"timestamp","message_id"]).drop_duplicates([*keys,"message_id"])
    sources = {k:(g.ns.to_list(),g.message_id.to_list()) for k,g in raw.groupby(keys)}
    lookups = {}
    for arow in a.itertuples(index=False):
        t, mid = arow.timestamp.value, arow.request_message_id
        times, mids = sources[(arow.project_key,arow.repository,arow.thread_id)]
        start, stop = bisect_left(times,t), bisect_right(times,t+30*DAY_NS)
        lo = max(0,start-3)
        selected = list(range(lo,stop))
        anchor_i = mids.index(mid, start,stop)
        was_capped = len(selected)>90
        if was_capped:
            keep = set(range(max(lo,anchor_i-3),min(stop,anchor_i+57)))
            keep.update(range(max(lo,stop-30),stop))
            selected = sorted(keep)
        ledger = {f"E{j:03d}":(mids[i], times[i]-t) for j,i in enumerate(selected,1)}
        lookups[arow.anchor_id] = (ledger, mid, was_capped)
    return lookups


def source_crosscheck(maps, histories, source):
    event_counts=defaultdict(Counter)
    for row in histories:
        if not yes(row["present"]):
            continue
        result=event_counts[row["event"]]
        result["archived_positives"]+=1
        ledger, _, _ = maps[row["anchor_id"]]
        first=row["first_local_id"]
        if first not in ledger:
            result["missing_local_id"]+=1
            continue
        mid,delay=ledger[first]
        if mid!=row["first_message_id"] or abs(delay/DAY_NS-float(row["days_after_request"]))>1e-7:
            result["different_message_or_time"]+=1
        else:
            result["exact_message_and_time"]+=1
    return [dict(source=source,event=e,**v) for e,v in sorted(event_counts.items())]


def audit_pointers(stages, maps, histories):
    counters = defaultdict(Counter)
    cutoff = defaultdict(Counter)
    history = {(r["anchor_id"],r["event"]):r for r in histories}
    assert len(history) == len(histories) == len(maps)*len(EVENTS)
    for stage, cases in stages.items():
        for aid, row in cases.items():
            ledger, mid, capped = maps[aid]
            for event in EVENTS:
                s = counters[stage,event]
                s["judgments"] += 1
                flag = yes(row[event+"__present"])
                first = row[event+"__first_local_id"]
                ev = ids(row,event,"evidence_local_ids")
                linked = ids(row,event,"linked_request_local_ids")
                if stage == "final":
                    old = history[aid,event]
                    s["flag_diff_vs_event_history"] += yes(old["present"]) != flag
                    if yes(old["present"]):
                        assert old["first_local_id"] in ledger
                        m, delta = ledger[old["first_local_id"]]
                        if m != old["first_message_id"] or abs(delta / DAY_NS - float(old["days_after_request"]))>1e-7:
                            raise ValueError("Reconstructed E-ID mapping differs from archived event history")
                        s["history_first_id_and_time_verified"] += 1
                if not flag:
                    s["negative_with_any_event_evidence"] += bool(first or ev)
                    continue
                s["positive"] += 1
                s["positive_in_message_capped_packet"] += capped
                s["first_present_in_evidence"] += first in ev
                s["valid_first_id"] += first in ledger
                s["has_nonempty_valid_evidence"] += bool(ev) and ev <= ledger.keys()
                s["missing_or_bad_evidence"] += not ev or not ev <= ledger.keys()
                targets = {ledger[i][0] for i in linked if i in ledger}
                s["exact_anchor_only_link"] += bool(linked) and linked <= ledger.keys() and targets == {mid}
                s["link_includes_anchor_plus_other"] += mid in targets and len(targets)>1
                s["link_omits_anchor"] += mid not in targets
                s["link_has_bad_reference"] += not linked or not linked <= ledger.keys()
                if first in ledger:
                    delay = ledger[first][1]
                    s["first_at_or_before_request"] += delay <= 0
                    s["any_support_after_first_event"] += any(i in ledger and ledger[i][1]>delay for i in ev)
                    s["linked_request_pointer_after_first_event"] += any(i in ledger and ledger[i][1]>delay for i in linked)
                    for day in DAYS:
                        if not (0 < delay <= DAY_NS*day):
                            continue
                        q = cutoff[stage,event,day]
                        q["strict_post_first_within_window"] += 1
                        q["any_linked_request_pointer_after_cutoff"] += any(i in ledger and ledger[i][1]>DAY_NS*day for i in linked)
                        q["any_evidence_after_cutoff"] += any(i in ledger and ledger[i][1]>DAY_NS*day for i in ev)
                        q["all_cited_evidence_resolved_by_cutoff"] += bool(ev) and all(i in ledger and ledger[i][1]<=DAY_NS*day for i in ev)
                        q["all_evidence_by_cutoff_exact_anchor_only"] += bool(ev) and all(i in ledger and ledger[i][1]<=DAY_NS*day for i in ev) and targets == {mid} and linked <= ledger.keys()
    evidence = [dict(stage=s,event=e,**v) for (s,e),v in counters.items()]
    windows = [dict(stage=s,event=e,day=d,**v) for (s,e,d),v in sorted(cutoff.items())]
    return evidence, windows


def adjudication_flow(stages):
    a,b,c,f = [stages[s] for s in STAGES]
    assert set(a)==set(b)==set(f) and set(c)<=set(f)
    flow = Counter()
    bins = defaultdict(Counter)
    for aid in f:
        p, q, z = a[aid], b[aid], f[aid]
        in_c = aid in c
        different = signature(p) != signature(q)
        flow["anchors"] += 1
        flow["material_disagreement"] += different
        flow["adjudicated"] += in_c
        flow["disagreement_without_adjudication"] += different and not in_c
        flow["adjudicated_without_material_disagreement"] += in_c and not different
        flow["final_equals_selected_row_all_exported_fields"] += z == (c[aid] if in_c else p)
        presence_diff = any(yes(p[e+"__present"]) != yes(q[e+"__present"]) for e in EVENTS)
        first_diff = any(p[e+"__first_local_id"] != q[e+"__first_local_id"] for e in EVENTS if yes(p[e+"__present"]) and yes(q[e+"__present"]))
        flow["any_event_presence_difference"] += presence_diff
        flow["agreed_presences_but_competing_first_id"] += first_diff and not presence_diff
        if in_c:
            matches = ("both" if signature(z)==signature(p)==signature(q) else
                       "primary" if signature(z)==signature(p) else
                       "audit" if signature(z)==signature(q) else "neither")
            flow["adjudicated_final_material_matches_"+matches] += 1
        confidence = min(float(p["overall_confidence"]), float(q["overall_confidence"]))
        group = "<0.80" if confidence < .8 else "0.80-<0.90" if confidence < .9 else "0.90-<0.95" if confidence < .95 else ">=0.95"
        bins[group]["matched_anchors"] += 1
        bins[group]["material_disagreements"] += different
        bins[group]["any_presence_difference"] += presence_diff
    return dict(flow), [dict(minimum_overall_confidence=g,**v) for g,v in sorted(bins.items())]

def secondary_audit(tables, maps, outcomes):
    grouped, cross = [], []
    fields = {
        "surrogate-consequence/v3.0.2/case_labels": ("high_actionable_feedback","high_same_target_linkage",
                "high_enactment","high_record_sufficiency","high_state_30","high_unresolved_named_condition"),
        "disposition/v1.0.3/case_labels": ("disp_final_disposition","disp_technical_record_sufficiency",
                "disp_artifact_level_only_closure_risk","primary_audit_core_agreement"),
        "pre-human-review/v2.0.5/case_labels": ("technical_assessability","final_case_class","trace_sufficiency",
                "chronology_valid","artifact_only_risk","rule_validated_strict"),
        "rcrc-episode/v2.0.0/audit_annotations": ("record_sufficiency",),
        "rcrc-episode/v2.0.0/adjudicated_annotations": ("record_sufficiency",),
        "rcrc-episode/v2.0.0/theme_assessments": ("status",),
        "development/v3.2.2/themes": ("status",),
        "codebooks/development_codebook": ("layer",),
        "multilabel-atomic/v2.0.1-quarantined": ("adjudicated","audited",)
    }
    for group, cols in fields.items():
        vals = tables[group]
        for col in cols:
            counts = Counter(str(row[col]) for row in vals)
            for cat, n in sorted(counts.items()):
                grouped.append(dict(source=group,field=col,category=cat,count=n,denominator=len(vals)))
    q = tables["surrogate-consequence/v3.0.2/case_labels"]
    pairs = [("revision","revision"),("renewed_response","renewed_evaluation"),("approval","approval"),
             ("human_verification","verification"),("evaluative_closure","closure"),("residual_work_transfer","transfer"),
             ("administrative_completion","artifact_terminal")]
    for field, name in pairs:
        for h in (7,14,30):
            counts=Counter()
            for r in q:
                aid=r["anchor_id"]
                old = yes(outcomes[aid][field+"__"+str(h)])
                stored = yes(r[f"frozen_{field}_{h}"])
                high = yes(r[f"high_{name}_{h}"])
                counts["copied_frozen_mismatch"] += stored != old
                counts[f"original_{int(old)}_other_{int(high)}"] += 1
                if high:
                    evidence = json.loads(r["high_"+name+"_evidence_ids"])
                    # The retrospective second-pass evidence list can contain multiple records.
                    ledger,_mid,_cap=maps[aid]
                    counts["with_undecodable_evidence"] += not evidence or any(i not in ledger for i in evidence)
                    counts["with_future_support"] += any(i in ledger and ledger[i][1]>DAY_NS*h for i in evidence)
                    counts["with_nonstrictly_later_support"] += any(i in ledger and ledger[i][1]<=0 for i in evidence)
            cross.append(dict(archived_event=field,alternative_event=name,day=h,anchors=len(q),**counts))
    return grouped,cross



def contributor_move_support(tables, maps):
    records=tables["surrogate-consequence/v3.0.2/case_labels"]
    counts=defaultdict(Counter)
    for r in records:
        moves=set(json.loads(r["high_contributor_moves"]))
        evidence=set(json.loads(r["contributor_move_evidence_ids_valid"]))
        ledger,_,_=maps[r["anchor_id"]]
        valid=bool(evidence) and evidence<=ledger.keys()
        for move in moves:
            row=counts[move]
            row["anchors_with_move"]+=1
            row["sole_move_in_request"]+= len(moves)==1
            row["with_strictly_later_valid_contributor_evidence"]+=valid and all(ledger[e][1]>0 for e in evidence)
            row["sole_move_with_later_evidence"]+=len(moves)==1 and valid and all(ledger[e][1]>0 for e in evidence)
            row["high_target_link_sufficient_record"]+=r["high_same_target_linkage"]=="high" and r["high_record_sufficiency"]=="sufficient"
    return [dict(move=move,overlapping_anchors=len(records),**v) for move,v in sorted(counts.items())]

def stage_intersections(stages,maps,secondary):
    """Three-stage consensus and secondary model do not constitute independent raters."""
    rows = []
    secondary_by_key = index(secondary,"anchor_id")
    for e,new in (("revision","revision"),("approval","approval"),("renewed_response","renewed_evaluation"),
                  ("evaluative_closure","closure"),("human_verification","verification")):
        counts=Counter()
        for aid,r in stages["final"].items():
            if not yes(r[e+"__present"]):
                continue
            counts["final_positive"]+=1
            a,b=[stages[s][aid] for s in ("primary","audit")]
            key=e+"__first_local_id"
            if not (yes(a[e+"__present"]) and yes(b[e+"__present"]) and a[key]==b[key]==r[key]):
                continue
            counts["both_stages_and_final_same_first"]+=1
            ledger,mid,_=maps[aid]
            ev=ids(r,e,"evidence_local_ids"); target=ids(r,e,"linked_request_local_ids")
            if not (r[key] in ledger and ledger[r[key]][1]>0 and ev and ev<=ledger.keys() and
                    {ledger[i][0] for i in target if i in ledger}=={mid} and target<=ledger.keys()):
                continue
            counts["plus_final_dated_evidence_and_exact_anchor_pointer"]+=1
            s=secondary_by_key.get(aid)
            if s:
                counts["also_in_secondary_frame"]+=1
                counts["secondary_flagged"]+=yes(s["high_"+new+"_30"])
                counts["secondary_flagged_and_same_first_cited"]+=yes(s["high_"+new+"_30"]) and r[key] in json.loads(s["high_"+new+"_evidence_ids"])
        rows.append(dict(event=e,**counts))
    return rows



def support_queue(stages, maps, histories, secondary, anchors, groups, private_directory=None):
    import os
    import tempfile
    sidx=index(secondary,"anchor_id")
    aidx=index(anchors,"anchor_id")
    keymap={r["episode_id"]:r["project_key"] for r in groups["rcrc-episode/v2.0.0/episode_project_keys"]}
    project_codes=defaultdict(set)
    episode_codes=defaultdict(set)
    for r in groups["rcrc-episode/v2.0.0/code_assignments"]:
        if r["message_id"]:
            episode_codes[r["episode_id"],r["message_id"]].add(r["code_id"])
            project_codes[keymap[r["episode_id"]],r["message_id"]].add(r["code_id"])
    names={"uptake":"", "revision":"revision","renewed_response":"renewed_evaluation",
           "human_verification":"verification","approval":"approval","evaluative_closure":"closure",
           "administrative_completion":"artifact_terminal","residual_work_transfer":"transfer"}
    codes={"uptake":("M13","M11","M03"),"revision":("M03","M11"),
           "renewed_response":("M01","M06","M10","M12","M22"),"human_verification":("M22","M16"),
           "approval":("M12","M13"),"evaluative_closure":("P10","M12","M14"),
           "administrative_completion":("M14",),"residual_work_transfer":("M24","P13")}
    totals=defaultdict(Counter)
    queue=[]
    for r in histories:
        if not yes(r["present"]):
            continue
        aid,e=r["anchor_id"],r["event"]
        ledger,mid,_=maps[aid]
        a,au,f=stages["primary"][aid],stages["audit"][aid],stages["final"][aid]
        first=f[e+"__first_local_id"]
        request_ns=pd.Timestamp(aidx[aid]["request_timestamp"]).value
        def timestamp(delay):
            return pd.Timestamp(request_ns+delay, tz="UTC").isoformat()
        ev=ids(f,e,"evidence_local_ids")
        linked=ids(f,e,"linked_request_local_ids")
        tm=[ledger[i][1] for i in ev if i in ledger]
        fmid,delay=ledger[first]
        o=sidx.get(aid)
        sname=names[e]
        exact=bool(linked) and linked<=ledger.keys() and {ledger[i][0] for i in linked}=={mid}
        sup=list(sorted(ev))
        history_row=dict(anchor_id=aid,event=e,first_message_id=fmid,first_timestamp=timestamp(delay),
                         evidence_max_timestamp=timestamp(max(tm)) if tm and ev<=ledger.keys() else "",
                         evidence_message_ids=json.dumps([ledger[i][0] for i in sup if i in ledger]),
                         exact_anchor_only=exact,strict_post=delay>0,
                         primary_same_first=yes(a[e+"__present"]) and a[e+"__first_local_id"]==first,
                         audit_same_first=yes(au[e+"__present"]) and au[e+"__first_local_id"]==first,
                         material_adjudicated=aid in stages["adjudicated"],
                         secondary_available=o is not None and bool(sname))
        for tag,row in (("primary",a),("audit",au)):
            lid=row[e+"__first_local_id"]
            history_row[tag+"_present"]=yes(row[e+"__present"])
            history_row[tag+"_first_message_id"]=ledger[lid][0] if lid in ledger else ""
            history_row[tag+"_first_timestamp"]=timestamp(ledger[lid][1]) if lid in ledger else ""
            history_row[tag+"_confidence"]=row[e+"__confidence"]
        if o and sname:
            history_row["secondary_positive"]=yes(o["high_"+sname+"_30"])
            sevid=json.loads(o["high_"+sname+"_evidence_ids"])
            history_row["secondary_cites_final_first"]=first in sevid
        else:
            history_row.update(secondary_positive="",secondary_cites_final_first="")
        queue.append(history_row)
        for c in codes[e]:
            tally=totals[e,c]
            tally["all_final_positive"]+=1
            original=episode_codes[r["episode_id"],fmid]
            any_project=project_codes[keymap[r["episode_id"]],fmid]
            tally["has_any_code_same_episode"]+=bool(original)
            tally["has_any_code_same_placement"]+=bool(any_project)
            tally["has_named_code_same_episode"]+=c in original
            tally["has_named_code_same_placement"]+=c in any_project
    anchor_queue=[]
    for anchor in anchors:
        aid=anchor["anchor_id"]
        asc={}
        for stage,records in stages.items():
            r=records.get(aid)
            asc[stage+"_assessable"]=yes(r["same_target_assessable"]) if r else ""
            asc[stage+"_positive_events"]=json.dumps([e for e in EVENTS if yes(r[e+"__present"])]) if r else ""
            asc[stage+"_confidence"]=r["overall_confidence"] if r else ""
        so=sidx.get(aid)
        asc.update(secondary_available=so is not None, secondary_target_link=so["high_same_target_linkage"] if so else "",
                   secondary_record_sufficiency=so["high_record_sufficiency"] if so else "",
                   secondary_enactment=so["high_enactment"] if so else "",
                   secondary_contributor_moves=so["high_contributor_moves"] if so else "")
        anchor_queue.append(dict(anchor_id=aid,material_disagreement=aid in stages["adjudicated"],**asc))
    if private_directory is not None:
        private_directory=private_directory.resolve()
        if private_directory.is_relative_to(ROOT.parent) or private_directory.is_relative_to(DEFAULT_ARCHIVE):
            raise ValueError("Choose private storage outside the public and source checkouts")
        private_directory.mkdir(mode=0o700,parents=True,exist_ok=True)
        if private_directory.stat().st_mode & 0o077:
            raise ValueError("Private directory must not allow group or public access")
        for filename,rows in (("annotation-evidence.csv",queue),("annotation-triage.csv",anchor_queue)):
            destination=private_directory/filename
            with tempfile.NamedTemporaryFile("w",dir=private_directory,newline="",delete=False) as out:
                writer=csv.DictWriter(out,fieldnames=rows[0].keys())
                writer.writeheader()
                writer.writerows(rows)
            os.replace(out.name,destination)
    return [dict(event=e,episode_code=c,**t) for (e,c),t in totals.items()]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",type=Path,default=DEFAULT_ARCHIVE)
    parser.add_argument("--tables",type=Path,default=ROOT/"tables")
    parser.add_argument("--private",type=Path,help="Optional protected directory for the case-level evidence queue")
    args=parser.parse_args()
    args.tables.mkdir(parents=True,exist_ok=True)
    def save(name,records):
        pd.DataFrame(records).to_csv(args.tables/("labels-"+name+".csv"),index=False)
    groups, inventory = audit_inventory(args.archive/"labels")
    get=lambda s:groups["rq3-request/v2.0.0/"+s]
    stages={s:index(get(s+"_annotations"),"anchor_id") for s in STAGES}
    save("inventory",inventory)
    save("stage-agreement",pair_comparisons(stages))
    save("stage-confidence",confidence_rows(stages))
    flow, bins = adjudication_flow(stages)
    save("disagreement-by-confidence",bins)
    map_inputs=(args.archive,get("request_anchors"),groups["rcrc-episode/v2.0.0/episode_project_keys"])
    alternate=build_packet_maps(*map_inputs,source="source_v320_messages_verified_roles")
    source_rows=source_crosscheck(alternate,get("event_history"),"verified role window")
    del alternate
    packet = build_packet_maps(*map_inputs)
    source_rows+=source_crosscheck(packet,get("event_history"),"broad raw archive")
    save("packet-source-check",source_rows)
    ev, windows = audit_pointers(stages,packet,get("event_history"))
    save("evidence-integrity",ev)
    save("cutoff-support", windows)
    counts, cross = secondary_audit(groups,packet,index(get("outcomes"),"anchor_id"))
    save("secondary-summary",counts)
    save("contributor-moves",contributor_move_support(groups,packet))
    save("secondary-comparisons",cross)
    save("reusable-candidates",stage_intersections(stages,packet,groups["surrogate-consequence/v3.0.2/case_labels"]))
    queue_summary=support_queue(stages,packet,get("event_history"),groups["surrogate-consequence/v3.0.2/case_labels"],get("request_anchors"),groups,args.private)
    save("episode-crosswalk",queue_summary)
    flow["reconstructed_request_packets"]=len(packet)
    flow["packets_capped_at_90_message_limit"]=sum(int(capped) for _,_,capped in packet.values())
    flow["primary_and_audit_complete_fields_equal"]=sum(row==stages["audit"][i] for i,row in stages["primary"].items())
    (args.tables/"labels-stage-flow.json").write_text(json.dumps(flow,indent=2,sort_keys=True)+"\n")


if __name__=="__main__":
    main()
