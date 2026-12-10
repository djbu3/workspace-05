# Paired collection results

The archive can identify actions absent from the focal placement file but present elsewhere in the same archive. On the broad repository frame, seven placements gained their first observed cross-author review. Ten other placements gained actions that changed their frequency while leaving their binary status positive. The seven newly positive placements account for 139 of the 328 recovered actions, 37 of the 70 additional placement–PR pairs and 47 of the 106 additional 60-minute sessions. The other ten account for 189 actions, 33 placement–PR pairs and 59 sessions. The denominator for a claim about an omission is the pooled archive. The number missing from all archived collections remains unknown.

## Method

A contains a contributor’s outgoing actions in the focal placement collection. B also admits records in another participant’s collection when the actor, recipient’s linked repository, and program year match, and a timestamped PR opening identifies a different opener. Both use the same source channels, normalized actors and opener evidence. A recipient's own records are retained. Indirect copies under another placement of the same focal account are excluded. Deduplication uses placement, repository, PR, record type and source ID. Copies agreed on timestamps. Each B action has unit weight. A contributor’s reviews of multiple PRs and multiple contributors’ reviews of the same PR define different placement–PR pairs.

The record schemas do not preserve the parent review identifier on each inline comment. We therefore use a time-based **session proxy**. Within one placement and PR, a gap strictly greater than 60 minutes starts a new session. This can combine formal submissions and inline comments or split a single human task. Actual time spent reviewing is unavailable. Checks at 30 and 240 minutes and separate UTC calendar-day grouping assess the dependence on that choice. Adding intervening events could join two sessions; no placement’s session count declined here.

The protocol predates the added calculations. The original action, PR and participant prevalence summaries were already known. Descriptive elaborations during implementation included paired contrasts in the omitted share, distinct-account rankings after deduplicating physical actions across placements, and holding A-positive membership fixed for comparison with B-positive rankings. The added split by previous positive status decomposes the already established 328-action total. Every comparison reuses this study archive.

## How the measurement unit changes the discrepancy

| Broad outcome | A | B | Net gain / B | 95% organization-resampling interval for net gain / B |
| --- | ---: | ---: | ---: | ---: |
| Distinct action records | 3,347 | 3,675 | 8.93% | 1.73–15.52% |
| Submitted reviews | 940 | 1,015 | 7.39% | 1.15–12.67% |
| Inline comments | 2,407 | 2,660 | 9.51% | 1.90–17.11% |
| Placement–PR sessions, 60 minutes | 1,588 | 1,694 | 6.26% | 0.97–10.28% |
| Distinct placement–PR pairs | 1,078 | 1,148 | 6.10% | 0.36–10.65% |
| Placements with any outgoing action | 229 | 236 | 2.97% | 0.47–5.50% |

All rows use the same 1,482 placements in 215 organizations. The prevalence difference for binary participation is 7/1,482 or 0.47 percentage points (95% organization-resampling interval 0.07–0.98). The omitted share for action counts exceeded the omitted share for positive placements by 5.96 points (paired interval 0.31–11.52). Corresponding differences against sessions and placement–PR pairs were 2.67 points (−0.16 to 5.80) and 2.83 points (−0.31 to 6.76). Volume and binary coverage differed in this archive. The ordering of the action, session and PR coverage gaps is more sensitive to the mix of organizations. Each interval uses the same 2,000 paired draws of whole organizations with replacement, seed 72811. All organizations, including those with zero counts, enter the resampling. The ranges describe sensitivity to organizational composition. The cohorts were selected by archive availability.

For the alternate session definitions, counts were 1,658→1,770 at 30 minutes, 1,486→1,584 at 240 minutes and 1,426→1,520 for placement–PR–days. Across these three definitions, the omitted fraction was 6.18–6.33%. [Totals and intervals](tables/collection-metrics.csv) · [Paired omitted-share contrasts](tables/collection-metric-contrasts.csv)

## Thresholds and rankings

| Minimum count per placement | Actions A→B | 60-minute sessions A→B | Distinct PRs A→B |
| ---: | ---: | ---: | ---: |
| 1 | 229→236 | 229→236 | 229→236 |
| 2 | 176→181 | 157→162 | 130→135 |
| 5 | 121→127 | 81→88 | 60→65 |
| 10 | 73→81 | 45→47 | 28→31 |

Each column uses the same 1,482 placements. All observed classification changes were gains. At the ten-action threshold, eight cases crossed the cutoff, or 8/81 pooled positives. At ten distinct PRs, three crossed, or 3/31. Threshold comparisons change which behavioral intensity qualifies and cannot establish the validity of any cutoff. [Thresholds and intervals](tables/collection-thresholds.csv)

Among the 236 broad B-positive placements the action-count Spearman correlation was 0.903. Across all 1,482 placements it was 0.982. Fourteen of the 236 moved at least ten midrank places. Of 25,372 pairs strictly ordered under both sources, 1,094 reversed. The remaining pairs in the 27,730 possible include ties. At a nominal top 20 with all cutoff ties retained, A selected 20 placements and B selected 21. Seventeen were shared. Restricting both rankings to the 229 originally positive placements yields a higher correlation of 0.978 and 310 reversals among 23,930 pairs strictly ordered under both sources. The lower correlation on the pooled-positive frame partly reflects newly visible participants. Under the earliest-placement-per-account rule, the corresponding positive-frame correlation was 0.896 across 219 placements. Ranking every roster member leaves many tied zeros. It gives a different impression than ranking the fixed set with at least one pooled action.

A distinct-account analysis deduplicated actions across placements attributed to the same account by normalized account, repository, PR, channel and source ID. Across 228 B-positive accounts, the correlation was 0.900 and 1,070 of 23,793 strictly ordered pairs reversed. Across all 1,422 known accounts the correlation was 0.985. An account observed in several years can have a longer exposure. Rankings describe counts within the archive and should not be interpreted as developer skill or productivity. [Placement ranks and ties](tables/collection-ranks.csv) · [Account ranks](tables/collection-account-ranks.csv)

## Robustness and concentration

- Broad recoveries were 85/893 pooled actions in 2023, 192/1,187 in 2024 and 51/1,595 in 2025. Binary gains were 1/373, 4/534 and 2/575 placements. Selecting one earliest placement per account left 326/3,444 additional actions and 5/1,422 gains. Across all 120 placements for repeated accounts the difference was 12/359 actions. For the 1,362 placements of nonrepeated accounts it was 316/3,316.
- Five of 215 organizations accounted for the 328 recovered actions. The three organizations with the most recoveries supplied 279/328, and the largest supplied 127/328. Removing each organization in turn left action omission fractions between 6.18% and 9.74%. Removing the five organizations with the greatest original action volume together left 49/2,176 recovered actions and one additional positive among 1,338 placements. Removing the three accounts at or above the top 1% cutoff among 223 A-active accounts left all 328 additional actions among 1,479 placements. Rankings, thresholds, and pooled estimates therefore depend on the quantity and distribution of captured records. Concentration under bulk removal precludes claiming a common effect across projects.
- The method recovered zero of the 404 pooled actions as additions in 120 single-placement organization–years. Across 1,362 placements in multi-placement organization–years, 328 of 3,271 pooled actions were additions. Some organizations may share repositories. A lack of recovery under this donor-dependent design gives little evidence about platform completeness for singleton sites.
- Under strict target repository linkage, actions increased from 952 to 1,236 (284/1,236, 22.98%), sessions from 477 to 565, distinct placement–PR pairs from 307 to 367, and positive placements from 85 to 92 (7/1,482). Under broad linkage, the corresponding gains were 328 actions, 106 sessions, 70 pairs and seven placements. Thus stricter linkage can retain fewer extra actions but a larger *proportion* of extra actions. Its accuracy for the intended study construct is unresolved. [Subgroup estimates](tables/collection-subgroups.csv) · [Recovery concentration](tables/collection-concentration.csv)

## Reproduction

Run `python -B scripts/collection.py` from this paper directory with the archive environment. The script reuses the Phase 2 normalization and link reconstruction, verifies broad and strict A/B action totals, placement–PR counts and binary classifications against the frozen tables, and exports aggregate results only. An independent SQL check of capture mechanism is reported separately. No participant, organization, PR or source-record identifiers are written by this script.
