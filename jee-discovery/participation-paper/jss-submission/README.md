# JSS submission package · Measuring Code Review Participation

**Ready for human scientific approval and completion of declarations.** The journal has received no submission. The principal result is that all 328 recoverable actions had no matching structured PR record in the focal thread or raw message inventory. Their recovery added 70 placement–PR pairs, 106 estimated sessions, and seven placements with a first recorded cross-author action. The paper localizes these omissions within the archive. Platform-wide recall and technical quality remain unknown.

[Manuscript PDF](manuscript/Manuscript.pdf) · [Editable Word manuscript](manuscript/Manuscript.docx) · [Editable text source](manuscript/Manuscript.md) · [Read the editorial decision](audit/EDITOR-DECISION.md)

## Files for the author and submission system

| Deliverable | Files |
|---|---|
| Article and author details | [Reading PDF](manuscript/Manuscript.pdf), [single-column Word file with native tables](manuscript/Manuscript.docx), [title-page template](manuscript/Title-page-template.docx) |
| Figures | [Figure 1 · repository boundaries, vector PDF](figures/figure-1.pdf), [editable SVG](figures/figure-1.svg), [Figure 2 · frequency thresholds, vector PDF](figures/figure-2.pdf), [editable SVG](figures/figure-2.svg), [separate captions](figures/Captions.txt). PNG fallbacks are embedded alongside the SVGs in the Word document. |
| Tables | [Table 1 · role definitions](tables/table-1.csv), [Table 2 · focal and pooled collections](tables/table-2.csv). Both are also native editable tables in the Word manuscript. |
| Research highlights | [Editable highlights](Highlights.docx), [plain text](Highlights.txt) |
| Letter to the editor | [Editable cover letter](COVER-LETTER.docx), [letter source](COVER-LETTER.md). Complete the author, date and prior-dissemination fields privately. |
| Supplementary materials | [Supplement S1 · PDF](supplement/Supplement-S1.pdf), [editable supplement](supplement/Supplement-S1.md), [standalone aggregate replication ZIP](supplement/Replication-package.zip) |
| Reproducibility | [Execution instructions](reproducibility/README.md), [analysis scripts](reproducibility/jee-discovery/participation-paper/scripts/), [15 frozen aggregate tables](reproducibility/jee-discovery/participation-paper/tables/), [collection specification](supplement/COLLECTION-ANALYSIS.md), [omission-location specification](supplement/MECHANISM-CHECK.md) |
| Data availability and declarations | [Data availability statement](DATA-AVAILABILITY.docx), [statement source](DATA-AVAILABILITY.md), [editable declaration worksheet](DECLARATION-TEMPLATES.docx), [declaration instructions](DECLARATION-TEMPLATES.md) |
| References | [Verified bibliography](references/references.md), [BibTeX](references/references.bib), [structured metadata](references/references.json) |

## Audit and submission readiness

[Journal instructions and verification limits](AUTHOR-GUIDE.md) · [Scientific claim audit](audit/NUMERICAL-AUDIT.md) · [Quantitative evidence ledger](audit/claim-ledger.csv) · [Citation and novelty audit](audit/CITATION-AUDIT.md) · [File checksums](SHA256SUMS.txt)

The [simulated editor's decision and responses](audit/EDITOR-DECISION.md) draw on three separately assigned AI critiques covering [measurement and methods](audit/SIMULATED-REVIEWER-METHODS.md), [novelty and literature](audit/CITATION-AUDIT.md), and [practical use and reproducibility](audit/REVIEWER-3.md). These are internal preparation materials. They are not reviewer reports from JSS, independent human validation, or files for submission to the journal.

The numerical baseline is [commit e76dd0e](https://github.com/djbu3/workspace-05/commit/e76dd0ee435a29843e80582bbb4b74410fb3211b). The audit distinguishes 1,574 retained repository-link rows from 1,573 distinct normalized placement–repository keys. It also clarifies the pooled fraction contrast, the definition of the focal role flag and the structured PR-key comparison. These corrections concern units and interpretation; the results and prior research remain frozen.

## Public verification

Use a local checkout of this directory. The following commands check existing evidence; none requires access to participant records.

```sh
sha256sum -c SHA256SUMS.txt
python3 -B reproducibility/jee-discovery/participation-paper/scripts/verify_release.py
python3 -B audit/check_claims.py
python3 -B audit/check_artwork_tables.py
```

The [standalone instructions](reproducibility/README.md) explain how to run the public checker after unzipping the replication package. They also document the separate, optional raw-data reproduction procedure for someone who already holds authorization. This preparation pass checked existing numerical evidence without re-running the participant-level experiments.

To rebuild the reading PDF, supplement PDF, artwork and article tables, install the [tested dependencies](reproducibility/jee-discovery/participation-paper/requirements.txt) in a separate Python environment, with system fonts and WeasyPrint's rendering libraries available. Then run:

```sh
python3 -B production/build.py
python3 -B production/word.py
python3 -B production/word.py --sources manuscript/Title-page-template.md DATA-AVAILABILITY.md
python3 -B production/package.py
```

The Word generator uses the standard library. Bibliographic records and published measurements are supplied locally. Fonts and the system PDF libraries can affect pagination or file bytes after a rebuild. The release manifest checks the distributed objects, while the scientific checkers verify the underlying values.

## Outstanding human requirements

1. **Authorship and scientific responsibility.** Agree the author list, order, affiliations, corresponding-author details and actual CRediT roles. Each named author must make an appropriate intellectual contribution, check the evidence, substantively review the text, and approve the version to be submitted. Keep private contact details and signed statements outside this repository.
2. **Ethics and permissions.** Obtain and record the applicable institutional determination for this secondary analysis and confirm data-holder permission for the aggregate results, code, descriptions and journal dissemination. State the actual limits on raw-data access. No approval, exemption, waiver or future grant of access has been asserted.
3. **Declarations.** Establish each author's funding and funder roles, competing interests, permissions, related work or prior dissemination, and exclusive-submission status. Verify the AI assistance in research and writing, the available tool/version information, and human accountability. Complete the journal's live declaration forms as applicable.
4. **Final journal check.** Confirm the current JSS guide and Editorial Manager fields, finish the title page and cover letter, and remove the bracketed completion fields from the article and administrative files. The canonical ScienceDirect guide returned HTTP 403 from the research environment. Current publisher policies and the accessible journal-specific guidance are documented in [the guide audit](AUTHOR-GUIDE.md). No signed declarations or participant-level records belong in this package.
