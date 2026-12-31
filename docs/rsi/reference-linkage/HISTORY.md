# Exclusions before scheduling reviews

The separate [versioned article check](edition.json) retrieved all 16 articles. Fourteen passed the structural checks. One had a different article type and one exceeded the bibliography limit. Four reviews provided at least five eligible citations and two provided at least 12. These counts describe singleton journals in the pilot. They motivate considering multiple articles per decision history. They do not measure retrieval performance.

## Independence of the source reviews

The two structural checks reserve 40 singleton components. Subtracting these from 485 candidates leaves at most 445 articles in 171 components. Keep the entire original calendar search and both pilot groups closed to use in evaluation. Before selecting a further article check the identities of these reviews against the [historical bibliographic inventory](../adaptive-audit/ELIGIBILITY.md), including previously extracted reference titles. This is in addition to the [first screen](ADMISSION.md).

The [earlier sources](../adaptive-audit/past_identity.py) include 249 PubMed baseline files and other historical linkage inventories. The newer [subject heading sample](../adaptive-audit/EXPANSION.md) includes 252 further baseline files and six preliminary identifier samples. Exclude hits to the complete 501 input files and all six samples. No access to the new heading study's allocations or writer records is needed. Use the identifier-only readers that block access to outcome and answer files. Include ineligible records when a matching field is available. Record positions scanned rather than presuming they are unique identities. A metadata hit does not imply that a paper was ever used for training or evaluation.

Use title, ASCII title, MED, PMC and DOI representations available in each source. Exclude papers linked to the pilot by an article identity, a retained cited work or a journal component before any full-text request. Preserve all reasons but count each removal once. Reconcile earlier and newly observed journal serials again after XML retrieval. A separate screen of prospective reference candidates must precede assignment. These tests do not imply independence of authors or absence of related reports.

## Integrity

Pin both the [protected reader](../adaptive-audit/past_identity.py) and its published commitments. Historical documents may be represented by signatures only. No historic outcome or threshold is reconstructed. The exclusion code has no network access and reports only counts and digests. To reproduce the checks locally, the original baseline projections, metadata and protected identity files are needed. The matching procedures cannot be reproduced with the public aggregate counts alone.
