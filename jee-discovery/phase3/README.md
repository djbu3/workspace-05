# Phase 3 · Review opportunities in engineering placements

**Historical GitHub requests are recoverable. A missing learner record remains ambiguous.** Pooling the retained archives supplied positive evidence of cross-author review for seven additional placements. A separate public test verified requests preserved after submission and withdrawal, and a structured team request. No new GSoC participant history was linked, and no technical experts or educators supplied ratings. [Final recommendation](FINAL-RECOMMENDATION.md) · [Publication decision](JEE-GO-NO-GO.md)

| Research question | Evidence and protocol |
|---|---|
| What historical records actually exist? | [API feasibility and costs](DATA-ACQUISITION-FEASIBILITY.md) · [Historical invitation audit](HISTORICAL-INVITATION-AUDIT.md) |
| How would we include people who never respond? | [Independent sampling and stopping rules](INDEPENDENT-SAMPLING-PROTOCOL.md) · [Time-stamped design](protocol/registered-design.md) |
| What did the original extracts miss? | [Collection bias](COLLECTION-BIAS-ANALYSIS.md) · [Phase 2 re-evaluation](PHASE2-REPLICATION-RESULTS.md) · [Measurement results](MEASUREMENT-VALIDITY-RESULTS.md) |
| What counts as an engineering judgment? | [Human validation protocol](HUMAN-VALIDATION-PROTOCOL.md) · [Expert instructions](materials/rater-guide.md) · [Calibration cases](materials/synthetic-calibration.md) |
| What would change for a learner? | [Educational consequences](EDUCATIONAL-CONSEQUENCES.md) · [Corroboration protocol](materials/learner-corroboration.md) · [Evidence status by source](tables/educational-evidence-status.csv) |
| What do earlier studies already establish? | [Focused novelty audit](FOCUSED-NOVELTY-AUDIT.md) · [Negative findings](NEGATIVE-FINDINGS.md) |

![Outgoing review actions captured only after pooling](figures/review-action-omissions.svg)

![Independent expert validation sample](figures/expert-validation-sample.svg)

## Reproducing the work

From this directory, verify the distribution and links using Python 3.11 or newer. The first command uses only the standard library. The second reruns all synthetic state and analysis checks, the educator planning simulation, the educational evidence table and both figures. It needs NumPy, pandas, SciPy and Matplotlib. Use the recorded versions for byte-for-byte reconstruction. Observed outputs were built with Python 3.14.4, NumPy 2.5.5, pandas 3.1.2, SciPy 1.18.1, Matplotlib 3.11.2 and PyArrow 26.0.1.

```bash
python -B scripts/reproduce.py
python -B scripts/reproduce.py --public
```

An authorized researcher with the complete original local layout can also run the following. The expected siblings are workspace-02 with its materialized LFS files and jee-discovery with the frozen original and Phase 2. The old human-audit key remains private. This command checks the prior file digests, reruns the roster selection, A/B and textual capture comparisons, and creates private crosswalks and two blank rating orders in a sibling directory outside this release. The public GitHub release intentionally does not contain those restricted inputs.

```bash
python -B scripts/reproduce.py --archive
```

The published API, schema and archive receipts are dated observations. To repeat the unlinked technical experiment, use a separate copy of this directory so that a later platform state does not overwrite the original receipts. The schema test is public and requires no GitHub token. The withdrawal-control script also streams two complete compressed public event hours and discards their raw records.

```bash
python -B scripts/api_probe.py
python -B scripts/positive_control.py
python -B scripts/team_control.py
python -B scripts/schema_probe.py
```

The repository-centered collector, offline comparator, expert scorer and educator scorer are provided for the separately authorized studies described in their protocols. Their public tests use fictional inputs. Only deidentified aggregate results and synthetic materials are published. The educator assignment table consists of hypothetical design slots. It contains no actual participants, educators or outcomes. [Private acquisition specification](INDEPENDENT-SAMPLING-PROTOCOL.md) · [Expert estimator](scripts/analyze_ratings.py) · [Educator estimator](scripts/educators.py) · [All aggregate tables](tables) · [Release checksums](release-sha256.json)
