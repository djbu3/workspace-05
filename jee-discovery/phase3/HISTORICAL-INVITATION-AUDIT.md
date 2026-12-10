# Which opportunity histories leave evidence?

A direct public request survives in at least some historical timelines after its target is no longer pending. Four checks establish the limited scope of that conclusion.

| Check | Exact observation | What remains unknown |
|---|---|---|
| Nine preselected PRs in three public tooling repositories | Two PRs had one individual request each. For 2/2 requests a later review from the same account was visible and the target was absent from the current list. | Platform conformance in these cases. Frequency among placements, silent nonresponders and deleted records is unknown. |
| Nine subsequent PRs in the same repositories, selected under the registered extension | Two additional PRs had a request, 2/2 followed by a visible submission by the requested account, zero removals in nine timelines. | Only timelines were examined in this block. The observations do not estimate review uptake. |
| One known-withdrawal software-tool PR | In 21 timeline rows, 2/2 removal events matched a strictly earlier request to the same target. Both removed targets were absent from the current list. Actor and explicit requester were present for 2/2 removals. | A deliberately positive control proves existence. It does not measure recall of removals, a response fraction or withdrawal prevalence. |
| One UI-selected code-owner team request in a software-tool PR | An anonymous timeline GET returned eight rows, including one dated request with an explicit requester and a structured team ID. Zero personal targets on this request. | A team can be identified separately. Actual members at that time and individual notification remain unknown. [Control design](protocol/team-control.md) · [Receipt](tables/team-control.json) |

All counts are exact within their inspected fixtures. No probabilistic sampling of the platform or GSoC occurred. The frozen supplemental plan identifies how the positive control was chosen. [Ranked sample](tables/api-field-coverage.csv) · [Control plan](protocol/platform-positive-control.md) · [Control receipt](tables/withdrawal-control.json)

For the same control PR, we streamed its entire creation UTC hour from GH Archive. Of 281,447 public events, 12 belonged to its repository and six were PR-family records with a recoverable PR number. Two matched the target, including its opening. In the complete UTC hour of its first documented withdrawal, of 145,672 events, 20 belonged to the repository and seven were PR-family records with a recoverable number. None matched the target. This verifies one cross-source discrepancy for one withdrawal hour and a successful opening lookup. It cannot distinguish upstream event publication, archive filtering, delayed emission or schema differences, or characterize other hours. A missing archive row cannot cancel the dated removal. [Hourly counts](tables/gharchive-hour-audit.json) · [Archive](https://www.gharchive.org/)

## Interpreting a single contributor and change

| Formal timeline before action or index | Independently observed review | Educational interpretation supported by adequate coverage |
|---|---|---|
| External direct request present | Yes, later within 14 days | Public response after a documented formal offer. Record separately whether the offer was still active. Receipt, motivation and causal influence remain unknown. |
| External direct request present | No after 14 days | A documented request without a visible response in the defined channel and interval. Report withdrawal, closure and right-censoring. Describing the person as having declined requires other evidence. |
| No dated direct request visible | Yes | Public participation without a prior recorded individual request on that PR. Team messages, informal invitations and private contact remain possible. |
| No dated direct request visible | No | Neither kind of public evidence in the complete frame. Whether the person had access to an opportunity remains unknown. |
| Unknown, team-only, missing sender/target, ambiguous time, partial history or private channel | Positive or unresolved | State what is positively observed, retain uncertainty for the affected dimensions, and request corroboration if it is central to the educational decision. |

A missed action is a second, independent attribute. The same person can have a formal request **and** a review missing from their participant-centered file. A/B-negative plus C-positive verifies a particular omission within common scope. It does not identify every missing action. The archive has no native record type for formal requests or removals, and text directed at a user is a separate form of evidence. An explicit team request supplies evidence at the team level. Historical team assignment, notification delivery, recognition, available time and permission to act cannot be inferred from a current membership list. No eligible linked C/D histories have been acquired. [Sampling protocol](INDEPENDENT-SAMPLING-PROTOCOL.md) · [Collection comparisons](COLLECTION-BIAS-ANALYSIS.md)
