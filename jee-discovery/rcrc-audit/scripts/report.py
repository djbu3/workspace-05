"""Render only release-ready aggregate cells; no private inputs or case text."""
from pathlib import Path
import pandas as pd

BASE=Path(__file__).resolve().parents[1]
T=BASE/"tables"
def table(path):
    return pd.read_csv(T/path)
d=table("prefix-outcomes.csv").set_index("horizon")
episode=table("prefix-episode-bounds.csv").set_index("outcome")
extra=table("prefix-episode-flag-sensitivity.csv").set_index("metric")
r=table("reuse-evidence-windows.csv")
links=table("prefix-permalink-only.csv").set_index("horizon")
comp=table("prefix-competing.csv").set_index(["horizon","request_multiplicity"])
ci=table("prefix-window-sensitivity.csv").set_index(["day","quantity","measure"])
measures=[
    ("focal_conversation","Any later focal discussion on the PR"),
    ("focal_commit_same_pr","Any later focal commit record on the PR"),
    ("requester_any_followup","Any later conversation action by the requester on the PR"),
    ("focal_linked_response","Contributor response with a literal target reference"),
    ("acknowledgment","Target-referencing contributor acknowledgment cue"),
    ("attempt_evidence","Target-referencing attempt statement or focal commit"),
    ("revision_claim","Target-referencing contributor claim of a completed change"),
    ("linked_commit","Focal commit message referencing target"),
    ("requester_linked_followup","Target-referencing follow-up by the original requester"),
    ("any_account_check_report","Target-referencing assertion of checking by an identifiable account outside the bot flag"),
    ("any_account_check_with_result","Same check with stated pass/failure in the same sentence"),
    ("any_account_unresolved","Explicit unresolved-language cue with target reference"),
]
lines=["# What the cutoff-specific evidence can establish","",
"All fixed-window cells use the same **5,378 eligible request messages** on focal-opened PRs. They cover 1,974 PRs, 555 placements, 157 organizations and 461 repositories. This is a census of the retained eligible anchors. Membership does not depend on future response or the old assessability label. The original request screen was retrospective. Its coverage of requests never selected is unknown. A single message can also ask for more than one change. [Population flow](tables/prefix-population.csv) · [Source frame](tables/history-request-density.csv)","",
"| Observed evidence per request | Episode, capped at 30d | 1d | 3d | 7d | 14d | 30d |",
"| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
for key,title in measures:
    e=episode.loc[key];lo=int(e.witness_lower);hi=int(e.day30_upper)
    vals=[str(int(d.at[k,key])) for k in ("1d","3d","7d","14d","30d")]
    lines.append("| "+" | ".join([title,str(lo) if lo==hi else f"{lo}–{hi}"]+vals)+" |")
lines.extend(["| Independently demonstrated request-specific code revision | Unknown | Unknown | Unknown | Unknown | Unknown | Unknown |",
"| Independently demonstrated technical resolution | Unknown | Unknown | Unknown | Unknown | Unknown | Unknown |","",
"The episode column is a partial-identification interval. The last independently witnessed event in the archived episode provides the lower bound. Day 30 provides the upper bound on a **30-day-capped** episode. The archive supplies no exact original endpoint for any of the 6,869 requests. The original bounded flags can still be reproduced. If we additionally trust their recorded timing constraints, the allowed intervals narrow. For target-referencing focal responses the interval narrows to **%d–%d**. These narrower bounds reuse historical classifications and are a sensitivity analysis. [Independent bounds](tables/prefix-episode-bounds.csv) · [Bounds conditional on historical flags](tables/prefix-episode-flag-sensitivity.csv)" % (extra.loc["focal_linked_response","definitely_present"],extra.loc["focal_linked_response","possibly_present"]),"",
"## Distinguishing outcomes","",
"The first three rows establish time and PR co-occurrence. To credit a target in the remaining rows, the later action must name its comment URL or quote a sufficiently long, uniquely matching passage of an already observed request. The rule rejects conflicting comment references, quotes shared by competing anchors, pure code blocks and events tied in time. It evaluates an actor's own prose separately from quotations. It cannot infer an implicit reply from proximity or a terminal PR state. 'Unique' concerns retained request messages on that placement and PR. An unrecorded or uncoded request can still be a plausible target. [Rules](scripts/signals.py) · [Cutoff implementation](scripts/cutoffs.py)","",
"Acknowledgment requires a receipt/intent cue. Attempt evidence requires first-person action language or a referencing commit. A claim of a completed change is still a report. Even the %d referencing focal commits provide no versioned edit or property-specific correctness criterion in the archive. For verification, separate a check report from a check that also states a result. A person reporting a successful check provides a different kind of evidence from independently reproduced technical resolution. For the narrow unresolved-language rule the output is a retrieval count. Silence cannot establish an unresolved request. At 30 days **%d/%d** lacked any of the specific disposition cues. This includes records with considerable activity. It does not estimate how many a specialist could classify." % (d.at["30d","linked_commit"],d.at["30d","no_targeted_disposition_evidence"],d.at["30d","n"]),"",
"At day 30, a direct permalink alone retrieved **%d** focal responses; admitting an unambiguous quotation gave **%d**. This sensitivity is evidence that the rule can miss ordinary conversational replies. English cues miss terse, multilingual and code-only answers. Explicit verification with a stated result may use a different sentence or different words. The strict surface counts cannot estimate true outcome prevalence, sensitivity or specificity. For actor scope, the original requester's strict check reports number **%d**; the broader known-account screen detects **%d**. Names and bot flags cannot establish human identity with certainty. [Permalink-only sensitivity](tables/prefix-permalink-only.csv) · [All account and requester outcomes](tables/prefix-outcomes.csv)" % (links.at["30d","permalink_focal_linked_response"],d.at["30d","focal_linked_response"],d.at["30d","explicit_check_report"],d.at["30d","any_account_check_report"]),"",
"## Competing requests and identifiability","",
"Retrospectively, **4,465/5,378** eligible anchors are on a PR with at least two distinct eligible request messages. Separately, by each anchor's day-30 cutoff, **%d** have at least two historical anchors of any original type on the same placement–PR. Within that latter group, there are **%d** anchors with a subsequent focal commit somewhere on the PR and **%d** with a focal commit explicitly linked by the retrieval rule. These comparisons show the gap between a recorded action and unique attribution. Reuse of one commit may be justified when it addresses several concerns together. [Competing-target table](tables/prefix-competing.csv) · [Historical shared first citations](tables/history-event-integrity.csv)" % (comp.loc[("30d","multiple_by_cutoff"),"n"],comp.loc[("30d","multiple_by_cutoff"),"focal_commit_same_pr"],comp.loc[("30d","multiple_by_cutoff"),"linked_commit"]),"",
"Only **%d/5,378** anchors have a later record on the same retained history at or beyond their day-30 cutoff. Seeing a later record does not prove complete coverage; absence of a later record does not prove an interrupted collection. Deleted activity, edits after creation, dates a commit was pushed to the PR and off-platform work remain unobservable. Counts are conditional on the archived timestamps and text snapshots. The independent pass does not read future messages or the old end-of-window state to classify an earlier prefix. Historical versions of mutable messages cannot be reconstructed from this archive. [Source scope](tables/history-source-window.csv)" % d.at["30d","any_record_at_or_beyond_cutoff"],"",
"## What earlier annotations still contribute","",
"This comparison holds the incoming PR frame fixed. The first column is the old full-window reading with first evidence dated by day 30. The remaining columns progressively require a strictly later event, already-dated complete support, an explicit link to the nominated anchor in the old assessment, the relevant actor and channel, agreement of primary and audit on the final first message, and an unshared first citation for that measure among strictly subsequent historical candidates. Revision requires a focal-authored commit for this comparison. Review return and verification require a conversation record from the original requester. The model could still have learned the target from later information or linked the wrong issue. These are reusable candidate lists, even when all filters pass.","",
"| Previous event | Old first by 30d | Dated support, role, source and target | Same first record across stages | Also unshared |",
"| --- | ---: | ---: | ---: | ---: |"])
for row in r[r.day==30].itertuples(index=False):
    lines.append(f"| {row.historical_event} | {row.historical_first_by_cutoff:,} | {row.cited_by_cutoff_anchor_actor_and_source:,} | {row.also_same_primary_audit_first:,} | {row.also_no_reused_first_same_measure:,} |")
metric=ci.loc[(30,"paired_difference_from_day1","focal_linked_response")]
lines.extend(["","The private case-level queue allows the investigator to retrieve corroborated candidates, disputed candidates and apparently negative cases without commissioning another round of automated labeling. Counts across the historical and prefix columns measure different evidence and must not be subtracted to estimate model error. [All five windows and overlap](tables/reuse-evidence-windows.csv) · [Annotation audit](ANNOTATION-AUDIT.md)","",
"## Which conclusions survive","",
"- **Survives.** More response evidence becomes observable after the first day. The gain in strictly target-referencing contributor responses from day 1 to day 30 was **%d/5,378**, or **%.2f percentage points** (95%% repository-resampling sensitivity **%.2f to %.2f points**). The interval describes repository composition; it does not correct systematic omission, date error or target misclassification. The original 30-day computational totals are recoverable from the retained assessments." % (metric.count_or_net_change,100*metric.fraction,100*metric.repository_sensitivity_low,100*metric.repository_sensitivity_high),
"- **Implementation artifact.** Simultaneous self-citations are not evidence of a later response. The historical strict-closure logic used a flag evaluated at the end of the 30-day input. Removing that flag alone changed zero bounded, day-1, day-3 and day-7 counts and two counts at each of days 14 and 30. This defect does not explain the historical 73-to-144 increase. The remaining full-window classifications still cannot support as-of verification.",
"- **Unidentified after correction.** The true percentages acknowledged, revised successfully, verified, and technically resolved, or the share of credit genuinely assigned to the wrong request. The 178-case historical approval–uptake ordering reversal could be read from the retained aggregates; the selected case list required for an independent cutoff-specific retest is absent. No observed check under a narrow rule is evidence only about that rule’s yield.",
"- **Publication decision.** On current evidence, proceed with Paper 1. Paper 2 has a verified measurement audit and genuine reuse value. An EMSE claim quantifying request-level attribution or technical resolution still requires an independent criterion. Use the prepared 48-request pilot only to decide whether people can distinguish competing targets at all. [Historical ablation](tables/history-end-flag-ablation.csv) · [Repository sensitivity](tables/prefix-window-sensitivity.csv) · [Pilot](PILOT.md) · [Closest competition](NOVELTY.md)"])
(BASE/"CUTOFF-RESULTS.md").write_text("\n".join(lines)+"\n")
