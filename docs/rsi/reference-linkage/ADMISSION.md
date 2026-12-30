# Identity screen for the two new strata

The [scope check](scope.json) returned 135 records for the restricted original query, 236 for proteomics and 306 for the molecule classes. No original record can be used. Reconcile the two new results in full. Save the same private fields as in the [first screen](FRAME.md), together with year agreement and the stratum. No full text, manuscript evidence, citation target or model output enters this screen.

## Sources of exclusions

1. Require a complete review with publication year 2026, first publication in the prespecified months, title signatures, journal name and ISSN, MED and PMC records and DOI. Reject every owner of a duplicate in the new frame.
2. Exclude any match to the 4,618 records of the first calendar search or to the 100,197 positions of the [earlier citation inventory](../citation-feedback/IDENTITY.md), by any of the five article keys.
3. Exclude every recovered [PubMed identifier](abstracts.json) from the structured abstract work.
4. Apply the [earlier catalogues](../citation-feedback/COVERAGE.md) with the existing [overlap implementation](../citation-feedback/screen.py). Include the additional title and DOI checks against the small untyped list of probe signatures. Count marginal overlaps separately from the first reason for removal.

Unite journal aliases across all three frames with the earlier component algorithm. Each candidate retains its stratum. Report article and component counts by stratum and overall. This is the initial screen. Before a study assignment check other title linkage and citation allocations, including cited titles where identity fields are available. A hit removes eligibility. Original and pilot material must stay separate from the evaluation. The first stage does not attest to author independence, a complete index history or novel source text.

## Scope of verification

Check every earlier receipt used by the historical readers and its article signatures. Save only retrieval metadata and aggregate counts in Git. The saved identity fields and cursors, which a protected reproduction needs, stay outside the checkout. For a repeat check run `python -B -E -S -X utf8 -W error admission.py --verify PIN` using the digest of [admission.lock](admission.lock). No model or online service participates in verification.
