# Measuring Code Review Participation: The Effects of Role Definitions, Repository Boundaries, and Data Collection

[Author names, affiliations and corresponding-author contact to be supplied by the authors.]

## Abstract

Where does review activity disappear from a participant-centered collection, and which measures change as a result? We compared overlapping GitHub extracts for 1,482 Google Summer of Code placements, holding contributor, calendar and eligible repositories fixed. Pooling extracts recovered 328 review actions on 70 placement–pull-request pairs. Every recovered action belonged to a pull request with no matching thread or message record in the focal extract. Action volume rose from 3,347 to 3,675, estimated sessions from 1,588 to 1,694, and positive placements from 229 to 236. Seven newly positive placements accounted for 139 recovered actions; ten previously positive placements accounted for 189. We also found that role flags changed across copies of the same event and that narrowing repository scope changed both the population and its recorded activity. Checking an artifact inventory as well as its events can distinguish omissions that a binary participation measure obscures.

**Keywords** · code review, mining software repositories, software measurement, pull requests, open source

## 1. Introduction

A project assessing how widely review work is shared might count everyone who reviewed a colleague's change at least once. A project assessing how that work is distributed also needs to know how often each person participated. If an extract misses a pull request (PR) on which an established reviewer wrote several comments, the first measure stays the same while the second changes. An audit confined to comments on PRs the collector already found would miss the discrepancy altogether.

Two other decisions enter before counting begins. An inline comment can be a change author's answer to a reviewer or a reviewer's evaluation of somebody else's patch. An archive role label can describe the actor relative to the person whose history was collected. Repository scope matters too. A contributor assigned to one repository may review a related change in another. Removing the latter repository can eliminate both a legitimate action and the contributor's eligibility for a study restricted to review-active people.

We examine these decisions in one archive of open-source placements. Several placement-centered extracts can contain the same event. That overlap allows a paired comparison: keep the target account, PR-opener lookup, calendar and eligible repositories constant, then change which extract supplies evidence. The central contribution is an empirical diagnosis of the level at which observable work disappeared. We locate each recovered event in relation to the original PR inventory, then follow the discrepancy through volume, frequency, rank and binary classifications.

We ask three questions. **RQ1:** How does the operational definition of reviewer participation affect the measured results? **RQ2:** How do repository boundaries and the selection of eligible placements affect them? **RQ3:** How does the collection perspective affect the measurement of review activity and participation?

## 2. Related work

GitHub mining studies have established that records can give an incomplete account of development. Kalliamvakou et al. (2016) documented changes that had been merged even though the corresponding PR status did not record a merge. Tang and Maruyama (2026) examined PR-related data loss across 30 repositories. These precedents concern what a field represents and what can be retrieved. Here an action survives in the archive. We ask why it can be counted for a contributor only after searching another person's extract, and how much that difference matters for a particular measure.

Review definitions depend on the substantive question. Thongtanunam et al. (2017) measured participation from the patch perspective, distinguishing reviewer involvement, discussion and initial feedback. Cánovas Izquierdo and Cabot (2022) included review of others' code in a contributor-role taxonomy and reported both actions and role membership. Bock et al. (2023) used project-maintained lists as an external criterion for identifying core developers. We examine the meaning of an archived field by following the same action across placement records. We make no claim about the appropriateness of these earlier studies' definitions.

Aggregation and repository selection have precedents as well. Hourri et al. (2025) grouped GitHub events into contributor activities across 2,851 repositories in the NumFOCUS community. Mockus et al. (2020) examined how shared development history connects multiple repositories and how grouping can join unrelated projects. Google Summer of Code (GSoC) interactions have themselves been assembled into research corpora, including OpenMent (Raoofian et al., 2025). Our contribution lies in estimating, on the same placements, how much a change of repository rule alters the eligible population, how much it alters observations for the retained people, and which discrepancies can be located by changing the source of the records.

## 3. Data and methods

### 3.1 Placements, repository links and dates

The archive contains 1,482 evidence-linked GSoC placements at 215 organizations in 2023–2025, representing 1,422 normalized account logins. A placement is a program project associated with a focal contributor. Accounts can recur across placements. Roster inclusion depends on linkable evidence and the source's census or configured-cap rule. We have no population sampling weights. We therefore use the entire retained roster when measuring the prevalence of recorded participation.

The archive distinguishes repositories used to identify an account from repositories in which activity was sought. The latter include 1,574 retained link rows: 596 marked rule-verified and 978 marked high-confidence provisional. After repository normalization, these represent 1,573 distinct placement–repository keys for 1,070 placements. The **broad** scope includes all retained keys. The **strict** scope applies the archived verification rule. A third rule restricts to links marked primary. These labels describe eligibility in the archive. None independently verifies that a particular action formed part of the assigned project.

The recorded searches covered issues and PRs authored by or involving the focal account. Query completion, including an empty result, does not establish exhaustive discovery. The broader extract contains 37,324 placement-linked thread rows and 526,888 placement-linked message rows. The role-enriched extract contains 267,689 rows from 1,009 placements. For review actions we use the retained standard program window for each year. We allow earlier PR opening records to establish authorship. Individual starts, leave and extensions are unavailable.

### 3.2 Defining a review and its direction

A review action is a formal PR review record or an inline review comment. General issue comments, ordinary commits and PR-body edits are outside this definition. A GitHub review can group multiple inline comments. The archive retains the endpoint type and event identifier but omits the inline comment's native parent-review identifier (GitHub, n.d.-a, n.d.-b). A count of review actions can therefore exceed a count of native reviews.

We normalized case and surrounding whitespace in account and repository names. We identified a PR by repository and PR number. The opener lookup uses captured PR opening records with one consistent, identifiable login and an opening timestamp at or before the event. Conflicting or missing evidence gives an unknown opener. Every focal review-channel record used in the main analysis had a classifiable opener. A *cross-author* action means the focal actor acted on a PR opened by a different known account. PR opener is an observable relation. It does not identify every code author or establish that the action contained a technical judgment.

For RQ1 we compare the placement-relative reviewer flag, any focal review-channel action, and cross-author actions in each channel. We use two denominators: the full roster and the placements in which the focal account used either review channel. For RQ2 we calculate three rates in sequence: broad actions among broad-active placements, broad actions among placements still active under the narrower rule, and narrower-scope actions among those same retained placements. Consecutive differences separate the population change from the within-placement scope change. They describe this ordering of restrictions. We also hold the roster denominator fixed.

### 3.3 Comparing collections and locating omissions

Collection **A** contains qualifying actions found in the target placement's own extract. Collection **B** adds eligible actions found in another account's placement extract. Both use the same pooled lookup for PR openers. A recovered record must match the target login, year and eligible repository, fall within the standard window, and concern a PR opened by another known account. The target event key contains placement, repository, PR number, channel and event identifier. Repeated copies count once within a placement. In a stricter donor comparison, the other focal account must already have acted on that PR.

For each event in B but absent from A we tested three questions in a separate SQL implementation. Does the focal thread inventory contain the matching repository and PR number? Does any row in the broader focal message extract carry that PR key? Is the exact review event present in those messages? The tests distinguish a missing artifact record from missing activity on an artifact already found. They cannot determine which historical API request or collector decision caused a PR to be absent. Mentions of a PR in free text do not constitute a structured PR record.

We count actions, distinct placement–PR pairs and placements with at least one action. To estimate sessions, we group consecutive actions by the same focal contributor on the same PR within the placement, starting a new group after a gap exceeding 60 minutes. We repeat the count at 30 and 240 minutes and by UTC calendar day. Sessions are temporal proxies. They do not reconstruct native review objects or elapsed labor. Because an added event can bridge earlier bursts, we report the net difference in session counts.

We compare thresholds of 1, 2, 5 and 10 observations for each unit. We rank placements by outgoing action count using midranks for ties, compare pairs strictly ordered in both collections and retain all ties at the top-20 boundary. We report Spearman correlations on the full roster, on placements positive in B, and on placements already positive in A. A separate account-level comparison deduplicates physical events across repeated placements.

For each unit we report the discrepancy relative to the pooled count, (B − A)/B. A binary prevalence change instead uses the full roster as denominator. We resample organizations with replacement 2,000 times, preserving the two measurements together, and report percentile intervals as sensitivity to organization composition. The conditional repository decomposition uses the 170 broad-active organizations; the full-roster collection analysis uses all 215. The archive counts are exact for the stated rules. The intervals do not cover omissions shared by both extracts, selection into the archive or identity error. The study was exploratory. Baseline counts and pooled totals were known before the session, ranking and omission-location analyses. We used no significance screen. OpenAI Codex assisted with analysis and plotting code. Python and SQL executed the defined counting rules; bootstrap analyses used recorded random seeds. No model supplied judgments about individual events. The historical model-build identifiers are unverified.

## 4. Results

### 4.1 RQ1. A reviewer flag can change while the review event stays the same

Across all 267,689 role-enriched rows, the reviewer flag matched three conditions: the row represented a formal review or inline comment, the actor was not marked focal for that placement, and the archive bot flag was false. The flag was positive on 58,110 rows, including 46,207 on focal-opened PRs and 11,903 on other-opened PRs. This equivalence establishes how the flag behaves in the archive; its original generating program and designers' intentions remain unavailable.

Of 87,082 distinct review-channel events, 882 appeared under multiple placements. In 222 of them, the author was focal in one placement. **All 222 switched reviewer flag across placement copies.** An analyst who deduplicates events before interpreting the flag can therefore obtain a different role simply by keeping a different copy.

Table 1 compares flags, channels and opener relations on the same people.

**Table 1. Placements positive under each definition in collection A.** The percentages use the same numerator with two different eligible populations.

| Indicator | Placements | Among 689 active | Among 1,482 on roster |
|---|---:|---:|---:|
| Focal action flagged as reviewer | 0 | 0.00% | 0.00% |
| Any focal review-channel action | 689 | 100.00% | 46.49% |
| Cross-author formal review | 145 | 21.04% | 9.78% |
| Cross-author inline comment | 189 | 27.43% | 12.75% |
| Either cross-author action | 229 | 33.24% | 15.45% |

Among the 229 cross-author placements, 105 appeared in both channels, 40 only in formal reviews and 84 only in inline comments. The other 460 review-active placements had focal review actions exclusively on their own PRs. Of 1,004 focal formal reviews, 940 were cross-author (93.63%). Of 17,037 focal inline comments, 2,407 were cross-author (14.13%). Treating all 18,041 focal records as reviews of others' work would include 14,694 own-PR actions.

### 4.2 RQ2. Restricting repositories changes both the population and the behavior counted

Figure 1 follows the denominator through each restriction. With broad links, 229/689 active placements had a recorded cross-author review (33.24%). Among the 377 placements still active under strict links, 106 had a cross-author action somewhere in the broad scope (28.12%). Searching only strict repositories for those same 377 left 85 positives (22.55%). Changing the population thus accounted for −5.12 percentage points (95% organization-resampling interval −10.39 to −0.72) and restricting actions for retained placements accounted for −5.57 points (−8.12 to −3.13). The combined difference was −10.69 points (−16.22 to −5.63).

![Two panels compare broad, retained-population and restricted-repository rates.](../figures/figure-1.svg)

*Figure 1. Cross-author participation under two repository rules. Within each panel the middle and right estimates use the same placements. Whiskers show 95% organization-resampling intervals.*

Under the primary-link rule, 635 placements remained active. Of these, 209 had reviewed across broad links and 176 had reviewed on primary links. The 5.52-point fall from 229/689 to 176/635 consisted of a 0.32-point population change and a 5.20-point change within retained placements. On the fixed roster of 1,482, the numerators were 229 under broad, 176 under primary and 85 under strict links. A label such as “restricted repository sample” would conceal the difference between these two mechanisms. The broad-to-strict conditional change was negative in all three years and after retaining only the earliest active placement for each account. Among the 117 organizations with any strict-active placement, however, rates fell in 52, stayed equal in 52 and rose in 13.

### 4.3 RQ3. The recoverable activity was missing at the PR-inventory level

Collection B contained 328 cross-author placement–actions absent from A, distributed over 70 placement–PR pairs and 17 placements. **For all 328, the focal extract contained neither a thread record nor a raw message row with the matching PR key.** No recovered event was missing solely from the review channel of a PR already present in the structured focal inventory. The pooled events also showed no conflicts in actor, timestamp, repository or PR across their retained endpoint copies. This localizes the observed discrepancy to which PRs the extract contained. It does not establish how many PRs both collections missed.

Table 2 traces these same recovered records through each measurement unit.

**Table 2. Cross-author activity on the same 1,482 placements.** A is the focal collection and B the pooled collection. Percentages and 95% organization-resampling intervals in the last column use B for the corresponding unit.

| Measurement unit | A | B | B − A | Difference as % of B (interval) |
|---|---:|---:|---:|---:|
| Review actions | 3,347 | 3,675 | 328 | 8.93 (1.73–15.52) |
| Formal review records | 940 | 1,015 | 75 | 7.39 (1.15–12.67) |
| Inline comments | 2,407 | 2,660 | 253 | 9.51 (1.90–17.11) |
| Estimated sessions, 60-minute gap | 1,588 | 1,694 | 106 | 6.26 (0.97–10.28) |
| Placement–PR pairs | 1,078 | 1,148 | 70 | 6.10 (0.36–10.65) |
| Placements with any action | 229 | 236 | 7 | 2.97 (0.47–5.50) |

Seven placements gained their first recorded cross-author review. They accounted for 139 of the 328 additional actions and 37 of the 70 additional placement–PR pairs. Ten already-positive placements accounted for the remaining 189 actions and 33 pairs. The seven newly positive placements had already been active in the review channel. On the roster, the binary gain was 7/1,482, or 0.47 percentage points (0.07 to 0.98). Among the 236 positives identifiable in B, A missed 7/236, or 2.97%. These fractions answer different questions.

The difference between the two pooled discrepancy fractions, for actions and for positive placements, was 5.96 points (paired organization-resampling interval 0.31 to 11.52). The corresponding contrast was 2.67 points for actions versus sessions (−0.16 to 5.80) and 2.83 for actions versus distinct placement–PRs (−0.31 to 6.76). The ordering of those intermediate measures was sensitive to the organization mix. Counting by time gaps addresses repeated posting without assuming that each comment was a separate review.

![Focal and pooled placement counts at four frequency thresholds for three measurement units.](../figures/figure-2.svg)

*Figure 2. Placements reaching an activity threshold in A and B. Each label gives the net gain in placements for that unit and threshold. Each panel uses the full roster.*

The frequency thresholds in Figure 2 give different classification changes. At ten actions, 73 placements qualified in A and 81 in B. At ten estimated sessions the counts were 45 and 47, and at ten distinct PRs they were 28 and 31. Action-count rank correlations were 0.982 on the roster, 0.903 among the same 236 pooled-positive placements and 0.978 among the 229 placements already positive in A. Among the pooled-positive placements, 1,094/25,372 pairs strictly ordered in both collections reversed order (4.31%). With cutoff ties retained, 17 placements appeared in both top sets, which contained 20 in A and 21 in B. The corresponding positive-account correlation after combining repeat placements was 0.900 across 228 accounts. Rank changes describe differences between records; they cannot identify the true order of contributors' review effort.

The number of recovered actions was 85/893 pooled actions in 2023, 192/1,187 in 2024 and 51/1,595 in 2025. Under strict links the counts were 952 actions in A and 1,236 in B, with 85 and 92 positive placements. Keeping each account's earliest roster placement recovered 326 actions and five positives across 1,422 placements. Five organizations supplied all 328 recoveries, including 279 from the three largest by recovery. Dropping the five organizations with the most outgoing actions in A left 2,176 pooled actions, of which 49 appeared only in B, and one newly positive placement among 1,338 retained placements. Supplement S1 and the accompanying aggregate files give the sensitivity specifications, cell counts and data dictionary.

## 5. Discussion

The binary outcome changed for less than half a percentage point of the roster. Yet a study of participation frequency would miss 328 actions, and a study following only contributors already known to review would overlook seven placements that collectively contributed 139 of those actions. Conversely, a study auditing only transitions from zero to one would never examine the ten already-positive placements that supplied the other 189. Agreement on whether an account participated tells us little about how many qualifying artifacts have entered its record.

The raw inventory comparison identifies a practical response. For these 70 placement–PR pairs, collecting more comments from PRs already in A would recover none of the 328 actions. An auditor needs another route to discover the PRs. For a collection that instead contains a PR but misses some of its events, inspecting endpoint coverage within known PRs may be appropriate. Teams can distinguish these situations by joining discrepancies back to both the artifact inventory and the event table. The absence of a complete platform denominator does not prevent this diagnosis for a verified discrepancy.

Scope restriction requires a different interpretation. The recovered events qualified under the same repository rule as the original events. Tightening the linkage rule, by contrast, deliberately changes the eligible behavior. A study of work in an assigned codebase and a study of cross-project participation have good reasons to select different boundaries. Reporting the rate for retained people *before* restricting their actions shows the reader how much of the apparent difference comes from the change in population.

For researchers reporting participation, the minimum useful description includes the actor, opener, event unit, eligible population, repository rule and discovery route. For a collection comparison, four counts clarify what changed: newly visible PRs, newly positive people, already-positive people gaining events, and threshold changes for the frequency measure actually used. A pooled extract with identifiable overlaps permits these checks. Their magnitudes will depend on donor coverage and local workflow.

## 6. Threats to validity

**Meaning of an action.** A different opener does not guarantee that someone evaluated unfamiliar code. Inline comments may coordinate work and approvals may carry no technical explanation. Login changes, shared authorship, unflagged bots, private reviews and activity outside GitHub limit what a trace can represent. The study measures recorded actions. No contributor or human reviewer independently established their substance, workplace meaning or quality.

**Coverage and date boundaries.** Both collections share the original search mechanisms and common opener lookup. Only 1,070 of the roster placements had any retained repository link. The exact number of eligible PRs absent from all extracts is unknown. Earlier checks including the full final calendar day of the archived standard window yielded 230 cross-author positives among 697 focal review-active placements, compared with 229/689 in the primary definition. Neither window captures each person's actual schedule. A PR may be mentioned without a structured PR key or may exist outside the archive altogether.

**Dependence and transportability.** Some contributors and repositories span organizations, and pooling has more ways to recover a PR where participant extracts overlap. In organization–years with one roster placement the observed recovery was 0/404 pooled actions across 120 placements. This does not establish complete collection at those sites. Organization resampling preserves one level of dependence; it cannot resolve selection into the archive or the concentration of recoveries in five sites. The evidence supports a diagnostic procedure across settings. Estimating the size of the discrepancy elsewhere would require data from those settings.

**Retrospective selection.** The same cohorts informed earlier analyses and the choice of topic. Independent SQL and Python implementations give the same principal counts, and a clean rerun reproduced all 15 final aggregate tables in the frozen research release. These checks establish computational agreement. No independent cohort or participant-linked repository enumeration tested total coverage.

## 7. Conclusion

Pooling overlapping extracts recovered 70 previously unseen placement–PR pairs. Every recovered action was on a PR missing from the structured focal inventory. This added 328 actions, 106 estimated sessions and seven positive placements, and changed which contributors met frequency thresholds. A role field and a repository filter introduced different discrepancies, each traceable to a decision about how to count. A participation audit should therefore ask two questions together: which artifacts entered the record, and what conclusion is being drawn from the events on them?

## Data availability and reproducibility

The accompanying reproducibility materials contain aggregate data, analysis code, input and output integrity checks, and instructions for reproducing the figures and tables. Participant-linked records and messages are restricted. Full reconstruction requires separate authorization to access the source archive. No open license for those records or offer of access on request is implied. The frozen aggregate release is available at [the research repository](https://github.com/djbu3/workspace-05/tree/e76dd0ee435a29843e80582bbb4b74410fb3211b/jee-discovery/participation-paper).

## Ethics and author declarations

This secondary analysis used existing records locally. The study involved no new participant-linked acquisition, participant contact or human ratings. [Authors to supply the institutional determination and data-holder authorization for dissemination.] [Authors to supply contributor roles, funding and competing-interest statements.]

## Declaration of generative AI and AI-assisted technologies

OpenAI Codex assisted in writing and checking analysis code, retrieving literature, drafting and revising text, and preparing plotting code. Numerical results derive from archived fields and deterministic or seeded calculations. The figures are data plots. No generative model assigned criterion labels. [Human authors to verify this account, complete the publisher's declaration and accept responsibility after review.]

## References

Bock, T., Alznauer, N., Joblin, M., Apel, S., 2023. Automatic Core-Developer Identification on GitHub: A Validation Study. ACM Transactions on Software Engineering and Methodology 32 (6), article 138, 1–29. [10.1145/3593803](https://doi.org/10.1145/3593803).

Cánovas Izquierdo, J.L., Cabot, J., 2022. On the analysis of non-coding roles in open source development: An empirical study of NPM package projects. Empirical Software Engineering 27 (1), article 18. [10.1007/s10664-021-10061-x](https://doi.org/10.1007/s10664-021-10061-x).

GitHub, n.d.-a. REST API endpoints for pull request review comments. GitHub Docs. [Documentation](https://docs.github.com/en/rest/pulls/comments) (accessed 11 December 2026).

GitHub, n.d.-b. REST API endpoints for pull request reviews. GitHub Docs. [Documentation](https://docs.github.com/en/rest/pulls/reviews) (accessed 11 December 2026).

Hourri, Y., Decan, A., Mens, T., 2025. A Dataset of Contributor Activities in the NumFocus Open-Source Community. In: 2025 IEEE/ACM 22nd International Conference on Mining Software Repositories (MSR). IEEE, pp. 159–163. [10.1109/MSR66628.2025.00035](https://doi.org/10.1109/MSR66628.2025.00035).

Kalliamvakou, E., Gousios, G., Blincoe, K., Singer, L., German, D.M., Damian, D., 2016. An in-depth study of the promises and perils of mining GitHub. Empirical Software Engineering 21 (5), 2035–2071. [10.1007/s10664-015-9393-5](https://doi.org/10.1007/s10664-015-9393-5).

Mockus, A., Spinellis, D., Kotti, Z., Dusing, G.J., 2020. A Complete Set of Related Git Repositories Identified via Community Detection Approaches Based on Shared Commits. In: Proceedings of the 17th International Conference on Mining Software Repositories. ACM, pp. 513–517. [10.1145/3379597.3387499](https://doi.org/10.1145/3379597.3387499).

Raoofian, E., Hendijani Fard, F., Adaji, I., Rodríguez-Pérez, G., 2025. OpenMent: A Dataset of Mentor-Mentee Interactions in Google Summer of Code. In: 2025 IEEE/ACM 22nd International Conference on Mining Software Repositories (MSR). IEEE, pp. 606–610. [10.1109/MSR66628.2025.00096](https://doi.org/10.1109/MSR66628.2025.00096).

Tang, B., Maruyama, K., 2026. A Large-Scale Investigation Into the Loss of Pull Request Data on GitHub. IEEE Access 14, 6927–6943. [10.1109/ACCESS.2026.3652670](https://doi.org/10.1109/ACCESS.2026.3652670).

Thongtanunam, P., McIntosh, S., Hassan, A.E., Iida, H., 2017. Review participation in modern code review: An empirical study of the android, Qt, and OpenStack projects. Empirical Software Engineering 22 (2), 768–817. [10.1007/s10664-016-9452-6](https://doi.org/10.1007/s10664-016-9452-6).
