# Review judgment benchmark

Start with the [publication decision](DECISION.md) and the [investigator launch checklist](RUN-PILOTS.md). This directory extends workspace-05 commit `005283d323b077f4e16d246d486b9efef7efbf9c` using the frozen local archive from workspace-02 commit `f6ab796bd1b7ad52af4c3799f86696fec7cf503d`. The release contains aggregate counts, analysis code, hashes and invented calibration cases. Private sample keys, participant text, model predictions and the two real, blank rater workbooks stay with the custodian.

## What was executed

| Method | Input and locked decision | Execution |
| --- | --- | --- |
| 1. Historical six-family rule | Exact Phase 2 directions, usable text and six-family screen | All 3,347 actions |
| 2. Expanded technical vocabulary | Union of method 1 and the fixed broader terms applied to raw review text, including code | All 3,347 actions. In the coverage CSV and private intermediates the field `m2` denotes added vocabulary alone (269). The reported benchmark union is 293, including 24 original positives the added terms alone would drop. |
| 3. Semantic, text only | Frozen, local English natural-language inference model. Two hypotheses distinguish a specific appraisal from acknowledgment, coordination or a general question. Compare entailment logits, then threshold the resulting score at 0.5. | 497 evaluation actions and 24 pilot actions |
| 4. Semantic, archive context | Same model, hypotheses and target budget (up to 96 tokens). Each of up to four earlier same-PR excerpts receives up to 28 tokens including its source label. Controls use a different earlier PR, or only an earlier SHA-linked commit message. | Both samples. A donor of the same channel, different PR and approximately matched context length was available for 496/497 evaluation actions. |
| 5. Independent human criterion | Two blinded engineers and adjudication, with an explicit unassessable category and a separate correctness code | 0/24 pilot actions and 0/497 evaluation actions independently rated |

The four semantic information conditions took 9.3 seconds for the pilot and 286.3 seconds for the evaluation on the local CPU setup. The score is an operating score with unknown calibration. On 15 of 18 invented examples with determinate intended outcomes (8 positive, 7 negative), the text-only and context predictions agreed with author intent on 10 and 9 cases, respectively. The other three are intentionally unassessable. These are implementation checks on constructed stimuli. They give no rates for real contributors. The [original comparison](DESIGN.md), [method hashes](benchmark-lock.json), [supplementary structural diagnostic](materials/diagnostic-note.md) and [sealed prediction digests](tables/pre-rating-receipt.json) document what was fixed and when. The placement-level comparison is exploratory.

## Reproduction

Run from this directory. The archive environment uses Python, pandas, NumPy and pyarrow, together with the frozen Phase 2/3 code in the parent directory. The separate inference environment in this run used Python 3.11, NumPy 2.2.6, onnxruntime 1.22.1, tokenizers 0.21.4 and openpyxl 3.1.5. A public-only checkout can run the offline synthetic integration checks and create an invented practice workbook. The model fetch accepts only a model directory and verifies three pinned public assets. Inference reads these assets locally. [Model revision](https://huggingface.co/Xenova/nli-deberta-v3-xsmall/tree/2a4f614a701367a02d51389039afc998faeda637)

```bash
"$DATA_PY" -B scripts/check.py
"$SHEET_PY" -B scripts/workbook.py demo /tmp/jee-synthetic-practice.xlsx
"$MODEL_PY" -B scripts/fetch_model.py "$MODEL_DIR"
"$MODEL_PY" -B scripts/semantic.py "$MODEL_DIR"
```

The following commands require the authorized, existing workspace layout, the original Phase 3 private draw and the original 120-case key. Set `STUDY_PRIVATE` to a dedicated directory outside every publication checkout. The archive command rebuilds private packets and keys, so use a new private working directory for a fresh reproduction. Workbooks will refuse to overwrite anyone's ratings. The original 497 case IDs, strata and selection probabilities must agree exactly. Sealing verifies the previously published SHA-256 digests. Private inputs and scores must stay in approved storage.

```bash
"$DATA_PY" -B scripts/archive.py "$STUDY_PRIVATE"
"$DATA_PY" -B scripts/suggestions.py
"$MODEL_PY" -B scripts/semantic.py "$MODEL_DIR" --private "$STUDY_PRIVATE"
"$DATA_PY" -B scripts/diagnostics.py "$STUDY_PRIVATE" --placements
"$DATA_PY" -B scripts/seal_predictions.py "$STUDY_PRIVATE"
"$SHEET_PY" -B scripts/workbook.py pilot "$STUDY_PRIVATE"
"$DATA_PY" -B scripts/repository_pilot.py init "$STUDY_PRIVATE/repository-bindings.csv"
```

[Context coverage](tables/context-coverage.csv) gives complete-frame denominators, source availability and action subgroups. [Model comparisons](tables/unlabeled-comparisons.csv) distinguish raw sampled counts from estimates weighted for the original probability design. [Structured proposals](tables/structured-suggestions.csv) and [placement counts](tables/placement-expression.csv) use a census of captured actions. The repeated use of this archive supports internal measurement diagnostics. External validity and changes in actual educator decisions remain open.
