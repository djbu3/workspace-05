# Supplement S1. Auditing review participation in overlapping extracts

## S1. Scope and units

The unit of eligibility is a program placement associated with a focal account. For role analysis a placement record supplies the frame in which an actor is labeled. For collection comparisons an event can be counted once per eligible placement after copies contributed by multiple extracts have been deduplicated. A placement–PR is one target placement combined with a normalized repository and PR number. A distinct account can have more than one placement. For rank calculations the unit and the population on which ties are evaluated must both be specified.

Collection A uses the target placement's action extract. B adds compatible action records found in another account's extract. Both use the same actor identity rules, year, target repository rules and PR-opener lookup. A known opener is required for a cross-author action. Actions in B but absent from A were matched to the original focal thread inventory and raw message table by the structured artifact key. A text mention, alias or incomplete key is outside that test. Activity absent from both A and B is unobservable.

## S2. Additional comparisons

**Table S1. Sensitivity to the unit of review frequency.** Each cell counts bursts or days within placement–PR pairs on the broad scope. A calendar day is defined in UTC. New events can bridge earlier bursts, so the difference in sessions is a net count.

| Unit | Focal extract | Pooled extracts |
|---|---:|---:|
| Sessions, 30-minute gap | 1,658 | 1,770 |
| Sessions, 60-minute gap | 1,588 | 1,694 |
| Sessions, 240-minute gap | 1,486 | 1,584 |
| Days with review activity on a PR | 1,426 | 1,520 |

**Table S2. Frequency thresholds on the 1,482-placement roster.** Each cell gives the focal count followed by the pooled count. The recorded classification can change by a different amount at each threshold.

| Minimum observations | Review actions A / B | Sessions A / B | Distinct PRs A / B |
|---:|---:|---:|---:|
| 1 | 229 / 236 | 229 / 236 | 229 / 236 |
| 2 | 176 / 181 | 157 / 162 | 130 / 135 |
| 5 | 121 / 127 | 81 / 88 | 60 / 65 |
| 10 | 73 / 81 | 45 / 47 | 28 / 31 |

**Table S3. Source perspective by program year.** Each comparison holds target repository eligibility and the standard program-year window fixed. The binary counts are for placements with at least one observed cross-author action.

| Year | Roster | Actions A / B | Binary positives A / B |
|---|---:|---:|---:|
| 2023 | 373 | 808 / 893 | 62 / 63 |
| 2024 | 534 | 995 / 1,187 | 89 / 93 |
| 2025 | 575 | 1,544 / 1,595 | 78 / 80 |

These annual estimates share the same collection infrastructure. Years should not be treated as independent external replications. For a site where only one placement is observable, the absence of an additional donor record supplies little evidence of coverage.

## S3. Reading the aggregate files

The reproducibility package supplies the full numeric cells in CSV format. The filenames in the following index are relative to its participation-paper/tables directory.

| Files | Content and interpretation |
|---|---|
| roles-indicators.csv, roles-flag-by-channel.csv, roles-flag-and-direction.csv | Counts, denominator frames and full-row equivalence of the placement-relative reviewer flag. Bot and focal indicators are the archive's designations. |
| roles-same-event-roles.csv | Counts of physical events shared across placement records and whether the reviewer flag changed in their copies. |
| roles-link-status.csv, roles-boundary-counts.csv, roles-boundary-sensitivity.csv | Link-row statuses and counts under broad, primary and strict repository boundaries. The middle conditional estimate keeps broad actions for the narrower eligible population. |
| omission-location.csv | Location of pooled-only events relative to the focal PR thread and message inventories and the exact event key. |
| collection-metrics.csv, collection-metric-contrasts.csv | Action, session, PR and participation counts, within-unit discrepancies and paired differences between discrepancy fractions. |
| collection-thresholds.csv | Positive classifications for each frequency threshold. Fraction of B and change per roster placement use different denominators. |
| collection-ranks.csv, collection-account-ranks.csv | Tie-aware comparisons on the stated population. Strict reversals exclude pairs tied in either collection. Account comparisons combine repeated placements. |
| collection-subgroups.csv, collection-concentration.csv | Year, donor availability, repeated-account, high-volume-unit and organization sensitivities. Groups ranked by initially observed volume differ from groups ranked by the number of recovered actions. |

## S4. Verification and limits

The public check compares aggregate identities and earlier frozen tables. With approved archive access, a separate option verifies checksums and reproduces the final aggregates in a temporary directory. The SQL comparison uses the archived fields and a separate implementation of the joins; it is a computational check on the same source. There is no response-independent platform reference. No event was newly retrieved or independently rated for this submission package.
