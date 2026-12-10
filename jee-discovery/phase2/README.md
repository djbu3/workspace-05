# Phase 2 research record

Start with the [ten-question recommendation](FINAL-RESEARCH-RECOMMENDATION.md), then the [preliminary results](PRELIMINARY-RESULTS.md) and [critical JEE assessment](JEE-REVIEWER-ASSESSMENT.md). The proposed topic is how to tell whether an engineering contributor had an opportunity to evaluate another person’s work. Recorded public action is the most securely identified part of that question.

| Research decision | Evidence |
|---|---|
| What can the source measure? | [Capability audit](DATASET-CAPABILITY-AUDIT.md), [field inventory](tables/field-inventory.csv), [archive inventory](tables/file-audit.csv) |
| What does theory predict and what is already known? | [Theory and observable tests](THEORY-TO-OBSERVATION.md), [literature matrix](LITERATURE-EVIDENCE-MATRIX.md), [novelty](NOVELTY-AUDIT.md) |
| What was planned and compared? | [Questions and human rubric](CANDIDATE-RESEARCH-QUESTIONS.md), [frozen experiments](EXPERIMENT-PROTOCOLS.md), [provenance of supplementary analyses](protocol/SUPPLEMENT.md) |
| What failed or may be explained another way? | [Negative findings](NEGATIVE-FINDINGS.md), [competing explanations](ALTERNATIVE-EXPLANATIONS.md), [ranking](CANDIDATE-RANKING.md) |
| Where are the numerical results? | [Full results](PRELIMINARY-RESULTS.md), [aggregate tables](tables), [exportable figures](figures) |

## Reproduction

The expected sibling directories are **workspace-02/** (the authorized complete source checkout with its LFS content) and **jee-discovery/** (the frozen phase-one folder including the local-only audit-sample key and empty forms). The inventory uses the git index and compares against both the repository source checksums and the original inventory. Exact baseline files are verified by digest. Run the following from the phase-two directory with the existing research environment. All analysis outputs are written inside phase2.

```bash
../.venv/bin/python -B scripts/reproduce.py
```

The main command requires no network. It verifies the core protocol hashes, executes A–E and the registered supplements, regenerates the literature matrix from saved public records, checks structural counts and the matched binary outcomes independently in DuckDB, recreates figures, and rechecks the original files. Outputs include [software versions and CSV hashes](tables/reproduction.json). To recheck only the public bibliography, run the bibliography script with network access, then run the matrix script. The bibliography program sends only public titles and DOI strings. Set the same software versions for byte-for-byte CSV reproduction. Figure PDFs may have different creation metadata.

The central results can be inspected without any access to raw text. For the count decomposition use [membership cells](tables/B-strict-membership.csv) and [all three rates](tables/B-strict-decomposition.csv). For uncertainty read the **lo** and **hi** bounds. Percentage-point contrasts in tables are stored as differences on a 0–1 scale. A blank interval means the contrast could not be estimated under the requested resampling rule. A zero bootstrap interval for an all-zero observed indicator does not calibrate the true prevalence of an unvalidated concept.

## Discovery chronology

The original phase was already visible, including its 229/689 and 85/377 counts, topic and validation design. New A–E comparisons were frozen locally before their outcomes were run. This is a dated local protocol and an unblinded continuation. The later amendments are exploratory.

| Order | Reason recorded before calculating that comparison | Link |
|---|---|---|
| 1 | Fixed all five baseline questions, outcomes, restrictions, time controls and default uncertainty. | [Core digest](protocol/freeze.json) · [Lexical specification](protocol/spec.json) |
| 2 | Sparse balanced technical cases and a small addressed-request set motivated open-vocabulary controls and search through another placement. | [Supplement](protocol/SUPPLEMENT.md) · [Digest](protocol/supplement-freeze.json) |
| 3 | The request recovery prompted a fixed-account, fixed-repository audit of all review actions across collections. | [Collection protocol](protocol/CAPTURE.md) · [Digest](protocol/capture-freeze.json) |
| 4 | Subsequent review anywhere was too broad to establish whether the particular week-four artifact was taken up. | [Exact-artifact protocol](protocol/ARTIFACT-UPTAKE.md) · [Digest](protocol/artifact-freeze.json) |
| 5 | The exact-artifact and addressed-request analyses had different risk sets and clocks. A final same-person, same-repository matched-PR comparison aligned these. | [Matched-request protocol](protocol/REQUEST-COMPARISON.md) · [Digest](protocol/request-freeze.json) |

The role and content studies use selected project-linked messages. Some PRs enter because of later participation, so a calendar that uses only earlier events for predictors cannot by itself eliminate selection in acquisition. The two review channels cover formal submissions and inline comments. Technical-family and rationale counts describe literal detection rules, with no completed human criterion labels. The original private key and all messages remain outside this output directory. [Privacy and validation](DATASET-CAPABILITY-AUDIT.md)
