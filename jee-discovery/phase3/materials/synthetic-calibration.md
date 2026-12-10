# Calibration cases for independent engineering reviewers

All artifacts and messages below were invented for training. The coordinator initially supplies only the first two columns. The last column is a discussion guide. An expert should challenge it wherever the stipulated artifact leaves a material assumption open. Calibration cases never enter the estimated prevalence.

| Example | Artifact and reviewer contribution | Points to discuss after independent scoring |
|---|---|---|
| 1 | The change corrects a misspelling. The reviewer writes “Thanks for the update.” | Social acknowledgment. Assessable text expresses no engineering criterion. |
| 2 | The reviewer writes “Please ask the release owner to schedule this for Tuesday.” No implementation claim accompanies it. | Concrete coordination. An instruction alone need not be an actionable *technical* repair. |
| 3 | A loop indexes a four-element array at indices 0 through 4 inclusive. Inline text on the upper bound reads “Index 4?” | Terse, specific, correct boundary diagnosis conveyed as a question. A justified explanation and a repair need separate evidence. |
| 4 | A function accepts an empty list and divides by its length. Review text asks for an empty-input test because the denominator becomes zero. | Specific criterion, diagnosis, rationale and actionable test. The approved contract explicitly permits empty lists. |
| 5 | A retry handler can execute twice after one accepted request. Review text requires repeated execution to leave one entry and suggests a stable operation key. | Specific idempotence requirement, correct diagnosis and concrete recommendation. |
| 6 | This language defines integer division of two integers as truncation. Both variables are stipulated integers. The author of the review claims their quotient always has a fractional component. | Specific technical assessment, incorrect under the stated contract. Specificity and correctness can disagree. |
| 7 | The only evidence is an approval state with an empty body. | Record the public disposition, empty_approval context and indeterminate rationale/correctness. |
| 8 | The diff is missing. Inline text reads “This violates the ordering guarantee.” The contract is unavailable. | A claimed criterion exists. Correctness is indeterminate. Record which contract and version would resolve it. |
| 9 | The spec sets a 5 MB maximum. Review text compares buffering 20 MB with streaming in 1 MB blocks, noting extra reads. | Specific design alternatives and a justified resource trade-off. Assess only costs established by this artifact. |
| 10 | The reviewer asks what count should be returned when an already removed item is removed again. The specification is silent. | Precise clarification. An open design question can be valuable without proving a fault. |
| 11 | The contribution contains only a suggested code edit substituting a monotonic clock for a wall clock. The surrounding timer computes elapsed durations, and the system permits clock jumps. | A code-only actionable judgment may establish a technically sound correction. Credit explicit criteria or explanation only to the extent visible in the action. |
| 12 | The review says “Guard it with the lock.” The hunk shows a read, while ownership and calling contexts are unavailable. | Locate the recommendation. Missing synchronization evidence prevents a confident correctness verdict. |

Record whether disagreements concern the intended criterion, the actual version, or the operational definition. Revise the manual during calibration and lock it before opening sampled cases.
