# What happened to this review request? Historical reconstruction and publication decision

**Proceed with Paper 1 as the submission priority.** Paper 2 recovers the historical calculations and demonstrates specific measurement failures. A subsequent message can be linked exactly to an archived record while its relationship to a particular technical request remains uncertain. The available evidence does not support a prevalence estimate for technically resolved requests or a general misattribution rate. A two-reader feasibility pilot is prepared in private storage. The current evidence supports conducting that pilot if authorized. It does not justify commissioning a new corpus of labels.

| Read | Decision it supports |
| --- | --- |
| [Existing annotation audit](ANNOTATION-AUDIT.md) | Which previous labels and evidence identifiers to reuse, how disagreements were adjudicated, confidence, secondary passes, apparently negative cases and human-validation status. |
| [Reconstruction and correction ledger](HISTORY-CORRECTIONS.md) | Original outcomes, source matches, leakage, actor/target errors, shared first events, missing episode endpoints, earlier segmentation and limitations of the smaller sensitivity study. |
| [Cutoff-specific results](CUTOFF-RESULTS.md) | What changes by days 1, 3, 7, 14 and 30 on the same incoming-PR frame, episode bounds, multi-request analysis, candidate reuse and publication decision. |
| [Pilot and investigator instructions](PILOT.md) | Private 48-request draw, stratification, independent day-7 and day-30 readings, treatment of uncertainty, release authorization and analysis. |
| [Focused novelty assessment](NOVELTY.md) | Prior request-resolution research, agent comment and coding-agent benchmarks, and the additional evidence needed for EMSE. |

## Reuse before new labeling

The full archive yielded 6,869 source-linked anchors and 15,300 source-matched positive first-event pointers. The private investigator index has one record per anchor. Its companion positive-event queue includes the supporting message IDs, times, primary/audit agreement, adjudication provenance and secondary evidence flags. Together they allow investigators to find conflicting cases as well as the cases most promising for relatively inexpensive review. The primary, audit, adjudicated, final and secondary model passes share records. Their agreement cannot establish accuracy.

We analyzed two populations. The original histories have 6,869 model-selected request messages, of which a retrospective model called 6,731 assessable. The corrected incoming-PR population contains 5,378 distinct messages from identifiable, nonfocal, nonbot-flagged accounts on focal-authored PRs. We retained unanswered cases. A whole-episode model originally nominated the requests. This limits inference about requests never selected. A physical message, request within that message, placement, PR and repository are different units.

## Reproducibility

The input is the authorized local workspace-02 archive at commit `f6ab796bd1b7ad52af4c3799f86696fec7cf503d`. The preceding workspace-05 release is `4c0c3878f80d3d73af8c92495130f2b5830b1333`. The new work reads the historic files. It does not query fresh participant data, write into historical results or send case text to hosted models. The data and rules can recover event times. No procedure here reconstructs a missing historical version of a comment, a reviewed file, when a commit was pushed, or an actual human rating.

From this directory use the existing archive Python with pandas, NumPy and pyarrow. Set `RC_PRIVATE` to a separate private directory outside both repositories, with owner-only access. The private output contains restricted source pointers, account keys and the blinded text packets. The public release contains no such records.

**Source integrity check.** SHA-256 matched for 207 of the 208 Phase 2 inventory files in the working checkout. The one difference was the working CSV copy of `source_v320_messages_verified_roles.csv`. Its original Git LFS object was present locally and matched the archived digest. All analyses here read the matching Parquet export wherever they use that table. The working CSV was excluded and left in place. All 72 items on the original transfer manifest could be verified using the preserved object for that CSV.

```bash
"$DATA_PY" -B scripts/history.py --private "$RC_PRIVATE"
"$DATA_PY" -B scripts/segments.py
"$DATA_PY" -B scripts/labels_audit.py --private "$RC_PRIVATE"
"$DATA_PY" -B scripts/cutoffs.py --private "$RC_PRIVATE"
"$DATA_PY" -B scripts/sensitivity.py --private "$RC_PRIVATE"
"$DATA_PY" -B scripts/reuse.py --private "$RC_PRIVATE"
"$DATA_PY" -B scripts/report.py
"$DATA_PY" -B scripts/check.py
```

Create new private pilot materials only in a fresh destination using the instructions in [PILOT.md](PILOT.md). Only the custodian should hold the historical queues, later-stage packet files and reader crosswalk together. No reader was contacted, and all real rating fields remain blank.

The [cutoff design](CUTOFF-DESIGN.md) was written before computing the new rule yields. Two implementation checks subsequently broadened the verification diagnostic to include any identifiable, nonbot-flagged account and required a stated result for the strict check indicator. A quotation accompanied by a conflicting explicit permalink is treated as ambiguous even if that other link does not identify an eligible request. The original model-stage outputs are unaffected by these refinements. [Executable checks](scripts/check.py) · [Historical and corrected comparisons](tables/reuse-evidence-windows.csv)
