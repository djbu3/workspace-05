# What the cutoff-specific evidence can establish

All fixed-window cells use the same **5,378 eligible request messages** on focal-opened PRs. They cover 1,974 PRs, 555 placements, 157 organizations and 461 repositories. This is a census of the retained eligible anchors. Membership does not depend on future response or the old assessability label. The original request screen was retrospective. Its coverage of requests never selected is unknown. A single message can also ask for more than one change. [Population flow](tables/prefix-population.csv) · [Source frame](tables/history-request-density.csv)

| Observed evidence per request | Episode, capped at 30d | 1d | 3d | 7d | 14d | 30d |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Any later focal discussion on the PR | 2780–3825 | 2505 | 3033 | 3483 | 3695 | 3825 |
| Any later focal commit record on the PR | 2210–3824 | 2556 | 3197 | 3605 | 3758 | 3824 |
| Any later conversation action by the requester on the PR | 4326–4680 | 4174 | 4381 | 4550 | 4625 | 4680 |
| Contributor response with a literal target reference | 119–145 | 113 | 127 | 142 | 144 | 145 |
| Target-referencing contributor acknowledgment cue | 16–19 | 15 | 17 | 19 | 19 | 19 |
| Target-referencing attempt statement or focal commit | 11–12 | 10 | 11 | 11 | 12 | 12 |
| Target-referencing contributor claim of a completed change | 10 | 9 | 10 | 10 | 10 | 10 |
| Focal commit message referencing target | 1–2 | 1 | 1 | 1 | 2 | 2 |
| Target-referencing follow-up by the original requester | 8–12 | 8 | 9 | 10 | 11 | 12 |
| Target-referencing assertion of checking by an identifiable account outside the bot flag | 1 | 1 | 1 | 1 | 1 | 1 |
| Same check with stated pass/failure in the same sentence | 0 | 0 | 0 | 0 | 0 | 0 |
| Explicit unresolved-language cue with target reference | 0 | 0 | 0 | 0 | 0 | 0 |
| Independently demonstrated request-specific code revision | Unknown | Unknown | Unknown | Unknown | Unknown | Unknown |
| Independently demonstrated technical resolution | Unknown | Unknown | Unknown | Unknown | Unknown | Unknown |

The episode column is a partial-identification interval. The last independently witnessed event in the archived episode provides the lower bound. Day 30 provides the upper bound on a **30-day-capped** episode. The archive supplies no exact original endpoint for any of the 6,869 requests. The original bounded flags can still be reproduced. If we additionally trust their recorded timing constraints, the allowed intervals narrow. For target-referencing focal responses the interval narrows to **119–120**. These narrower bounds reuse historical classifications and are a sensitivity analysis. [Independent bounds](tables/prefix-episode-bounds.csv) · [Bounds conditional on historical flags](tables/prefix-episode-flag-sensitivity.csv)

## Distinguishing outcomes

The first three rows establish time and PR co-occurrence. To credit a target in the remaining rows, the later action must name its comment URL or quote a sufficiently long, uniquely matching passage of an already observed request. The rule rejects conflicting comment references, quotes shared by competing anchors, pure code blocks and events tied in time. It evaluates an actor's own prose separately from quotations. It cannot infer an implicit reply from proximity or a terminal PR state. 'Unique' concerns retained request messages on that placement and PR. An unrecorded or uncoded request can still be a plausible target. [Rules](scripts/signals.py) · [Cutoff implementation](scripts/cutoffs.py)

Acknowledgment requires a receipt/intent cue. Attempt evidence requires first-person action language or a referencing commit. A claim of a completed change is still a report. Even the 2 referencing focal commits provide no versioned edit or property-specific correctness criterion in the archive. For verification, separate a check report from a check that also states a result. A person reporting a successful check provides a different kind of evidence from independently reproduced technical resolution. For the narrow unresolved-language rule the output is a retrieval count. Silence cannot establish an unresolved request. At 30 days **5347/5378** lacked any of the specific disposition cues. This includes records with considerable activity. It does not estimate how many a specialist could classify.

At day 30, a direct permalink alone retrieved **5** focal responses; admitting an unambiguous quotation gave **145**. This sensitivity is evidence that the rule can miss ordinary conversational replies. English cues miss terse, multilingual and code-only answers. Explicit verification with a stated result may use a different sentence or different words. The strict surface counts cannot estimate true outcome prevalence, sensitivity or specificity. For actor scope, the original requester's strict check reports number **0**; the broader known-account screen detects **1**. Names and bot flags cannot establish human identity with certainty. [Permalink-only sensitivity](tables/prefix-permalink-only.csv) · [All account and requester outcomes](tables/prefix-outcomes.csv)

## Competing requests and identifiability

Retrospectively, **4,465/5,378** eligible anchors are on a PR with at least two distinct eligible request messages. Separately, by each anchor's day-30 cutoff, **4515** have at least two historical anchors of any original type on the same placement–PR. Within that latter group, there are **3323** anchors with a subsequent focal commit somewhere on the PR and **2** with a focal commit explicitly linked by the retrieval rule. These comparisons show the gap between a recorded action and unique attribution. Reuse of one commit may be justified when it addresses several concerns together. [Competing-target table](tables/prefix-competing.csv) · [Historical shared first citations](tables/history-event-integrity.csv)

Only **858/5,378** anchors have a later record on the same retained history at or beyond their day-30 cutoff. Seeing a later record does not prove complete coverage; absence of a later record does not prove an interrupted collection. Deleted activity, edits after creation, dates a commit was pushed to the PR and off-platform work remain unobservable. Counts are conditional on the archived timestamps and text snapshots. The independent pass does not read future messages or the old end-of-window state to classify an earlier prefix. Historical versions of mutable messages cannot be reconstructed from this archive. [Source scope](tables/history-source-window.csv)

## What earlier annotations still contribute

This comparison holds the incoming PR frame fixed. The first column is the old full-window reading with first evidence dated by day 30. The remaining columns progressively require a strictly later event, already-dated complete support, an explicit link to the nominated anchor in the old assessment, the relevant actor and channel, agreement of primary and audit on the final first message, and an unshared first citation for that measure among strictly subsequent historical candidates. Revision requires a focal-authored commit for this comparison. Review return and verification require a conversation record from the original requester. The model could still have learned the target from later information or linked the wrong issue. These are reusable candidate lists, even when all filters pass.

| Previous event | Old first by 30d | Dated support, role, source and target | Same first record across stages | Also unshared |
| --- | ---: | ---: | ---: | ---: |
| uptake | 3,283 | 1,376 | 1,084 | 771 |
| revision | 3,068 | 1,877 | 1,538 | 868 |
| renewed_response | 1,839 | 1,336 | 928 | 493 |
| human_verification | 308 | 85 | 39 | 22 |

The private case-level queue allows the investigator to retrieve corroborated candidates, disputed candidates and apparently negative cases without commissioning another round of automated labeling. Counts across the historical and prefix columns measure different evidence and must not be subtracted to estimate model error. [All five windows and overlap](tables/reuse-evidence-windows.csv) · [Annotation audit](ANNOTATION-AUDIT.md)

## Which conclusions survive

- **Survives.** More response evidence becomes observable after the first day. The gain in strictly target-referencing contributor responses from day 1 to day 30 was **32/5,378**, or **0.60 percentage points** (95% repository-resampling sensitivity **0.28 to 0.97 points**). The interval describes repository composition; it does not correct systematic omission, date error or target misclassification. The original 30-day computational totals are recoverable from the retained assessments.
- **Implementation artifact.** Simultaneous self-citations are not evidence of a later response. The historical strict-closure logic used a flag evaluated at the end of the 30-day input. Removing that flag alone changed zero bounded, day-1, day-3 and day-7 counts and two counts at each of days 14 and 30. This defect does not explain the historical 73-to-144 increase. The remaining full-window classifications still cannot support as-of verification.
- **Unidentified after correction.** The true percentages acknowledged, revised successfully, verified, and technically resolved, or the share of credit genuinely assigned to the wrong request. The 178-case historical approval–uptake ordering reversal could be read from the retained aggregates; the selected case list required for an independent cutoff-specific retest is absent. No observed check under a narrow rule is evidence only about that rule’s yield.
- **Publication decision.** On current evidence, proceed with Paper 1. Paper 2 has a verified measurement audit and genuine reuse value. An EMSE claim quantifying request-level attribution or technical resolution still requires an independent criterion. Use the prepared 48-request pilot only to decide whether people can distinguish competing targets at all. [Historical ablation](tables/history-end-flag-ablation.csv) · [Repository sensitivity](tables/prefix-window-sensitivity.csv) · [Pilot](PILOT.md) · [Closest competition](NOVELTY.md)
