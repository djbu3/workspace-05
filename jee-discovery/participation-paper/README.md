# Measuring Code Review Participation

[Read the paper (PDF)](MANUSCRIPT.pdf) · [Editable manuscript](MANUSCRIPT.md) · [Critical reviewer report and venue decision](REVIEWER-REPORT.md)

The submission priority is the **Journal of Systems and Software**. The distinguishing result is that every one of 328 recovered review actions belonged to a PR absent from the focal placement’s *entire raw inventory*. Records recovered from another extract affected 17 placements. Seven acquired their first evidence of cross-author review, while ten already positive placements gained more activity. The 70 additional placement–PRs could not have been recovered by searching existing PRs for more comments.

## Evidence and chronology

| Question | Historical component | Additional work for this paper |
|---|---|---|
| What counts as participation? | Common-denominator flag, endpoint and cross-author counts from the original discovery and Phase 2. | Full-table role equivalence, same-event role changes across duplicated placement records, channel-specific counts and denominators. [Roles and boundaries](roles-boundaries.md) |
| Which people and repositories enter? | Phase 2 broad/strict decomposition and Phase 3 computational recheck. | Primary-repository alternative, fixed roster and frequency denominators, high-volume exclusions and repeated-login contrasts. [Boundary counts](tables/roles-boundary-counts.csv) |
| What does a participant-centered search miss? | Pooling previously recovered 328 cross-author actions and seven positive placements. Phase 3 quantified site dependence. | Sessions, frequencies, thresholds, paired metric comparisons, placement and account ranks and concentration. [Specification](COLLECTION-ANALYSIS.md) · [Results](collection-results.md) |
| Where do omissions first appear? | The size of the discrepancy was known. | A new SQL implementation tests whether the PR, a message, or just the target event was absent from the broader focal extract. [Specification](MECHANISM-CHECK.md) · [Result](tables/omission-location.csv) |

The closest competitors and differences in measurement targets are documented in the [focused evidence review](RELATED-EVIDENCE.md). These are exploratory analyses of the same records. The counts have a second computational implementation. The archive supplies no independent platform denominator or completed human criterion. Paper 2 and the original releases are preserved separately.

## Reproducing the paper

Keep this directory inside `jee-discovery`, alongside the frozen `phase2` and `phase3` directories from the previous release at `085ac1e739b34a3a113c29cf6fd066e01539cdc0`. To use the individual analysis scripts with their default layout, place a separately authorized `workspace-02` checkout next to `jee-discovery`. Its required revision is `f6ab796bd1b7ad52af4c3799f86696fec7cf503d`. Access to that archive is controlled separately. For verification, an authorized checkout may be elsewhere and passed by path. No API token or network collection is required. All six Parquet inputs matched their source manifest digests; an unused working CSV copy that differed from the archive was excluded.

From this directory, using standard Python for the first command and the research environment for the others:

```bash
python3 -B scripts/verify_release.py
python3 -B scripts/verify_release.py --source /path/to/authorized/workspace-02 --rerun
python3 -B scripts/render.py
```

The public check reconciles the 15 aggregate tables, compares them to frozen results and checks the release schema. The second command reads authorized inputs, reruns all three analyses in a temporary output tree and checks the regenerated tables. It leaves previous study directories intact. The third command needs only public tables and manuscript source, and recreates the two vector figures and reading PDF. Use CPython 3.14.4 and the [tested dependency versions](requirements.txt) for exact computational reproduction. PDF pagination can depend on fonts and the system rendering libraries.

[Institutional, authorship and journal-submission requirements](REVIEWER-REPORT.md) remain open. The release contains no individual identifiers, review messages, human ratings, or participant-level rankings.
