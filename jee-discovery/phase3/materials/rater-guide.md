# Independent technical review instructions

Use only assigned, authorized cases. Do not search the repository, people or conversations independently. Code the action as it appeared when the review was submitted. Each rater receives their own randomly ordered case codes. Record the version of this codebook. Work independently, save your ratings, and indicate the exact dimension on which additional context is needed. Keep notes inside the approved environment and avoid copying messages.

**Read in this order.** First inspect the anonymous review event and its neutral channel description. Then inspect the supplied version of the change, surrounding lines or tests, and necessary earlier discussion. Code an engineering judgment only when evidence connects the reviewer's own decision to the artifact. Do not infer an assessment from the difficulty of the underlying code. Hide lexical flags, invitation status, other raters, calendar position, contributor seniority, PR outcome and later repairs.

**Context** is one of adequate, partial, insufficient, or empty_approval. A short comment is eligible for the full range of scores. An empty approval can establish a disposition. When it gives no rationale or identifiable claim, record empty_approval, use U for inferential dimensions, and mark correctness indeterminate. Do not infer that the person did no thinking.

Score each dimension independently. Use 0 when it is absent from an assessable action, 1 for a general instance and 2 for a specific, artifact-supported instance. Use U when the material cannot distinguish absence from missing context. Multiple functions may apply.

| Dimension | General → specific evidence |
|---|---|
| Social acknowledgment | Thanks or assent → acknowledgment directed at a specific earlier contribution, with no new technical claim. |
| Coordination | General scheduling or ownership → a concrete handoff, release dependency or request for someone else to act. |
| Clarification | Asks what was intended → identifies a concrete condition whose answer would change interpretation. A question can also express a technical diagnosis. |
| Technical diagnosis | Names a possible problem → locates the operation, triggering condition, discrepancy or failure in this version. |
| Explicit engineering criterion | Invokes a broad value → states an invariant, requirement or testable design expectation that applies here. |
| Justified evaluation | Gives a generic reason → relates artifact, criterion and consequence. The word “because” is optional. |
| Actionable recommendation | Suggests change → offers a feasible repair or discriminating test with enough detail to act. |
| Alternative or trade-off | Mentions another option → compares options under a stated cost, constraint or risk. |

**Correctness** is correct, partly, incorrect, indeterminate or not_applicable. A relevant technical claim can be wrong. Distinguish a preference from a requirement. Check preconditions, units, edge cases and existing guarantees at the reviewed revision. Where the patch or a dependency is unavailable, mark indeterminate. Later acceptance or rejection by a maintainer does not establish correctness.

**Primary derived outcome.** A demonstrated, technically supported judgment requires a specific diagnosis or criterion (a 2 on either) and correctness rated correct. A specific incorrect claim is an observed unsuccessful evaluation under this definition. Partial correctness, unassessable evidence, and empty approvals are indeterminate. Fully assessable interactions without an artifact-specific claim score zero on this particular observable outcome. Retain diagnosis, criterion, justification, action and trade-off as distinct dimensions. Do not sum them into a skill score or equate absence of public evidence with lack of ability.

Two experts first code the synthetic examples, discuss disagreements, and revise only on a separate authorized pilot before freezing the manual for the evaluation sample. Any examples drawn from the study archive for real calibration must be removed from a final scored sample or replaced under a documented probability rule. Use a third domain expert to adjudicate only after locking original ratings. Preserve disagreements, contextual insufficiency and identifiable reasons for abstention. Never supply an inferred “correct” label for an unseen code version.
