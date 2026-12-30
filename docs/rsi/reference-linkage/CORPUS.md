# Version 1 review collection

## Population and request order

Schedule every [historically screened source](identity_scan.json). Use the order of SHA-256 on the canonical JSON array containing `versioned-review-series-2026-1` and the MED identifier. No article in either preceding pilot or in the original calendar search may enter. The [plan](corpus.lock) binds the screen, the order of all requests, the permitted edition, parsing rules and software. No evidence from a draft or a ranking is involved.

Use the [documented version 1 edition](EDITION.md), with one serial request stream and no other source. Retain every unavailable article, missing object, disallowed license and structural exclusion in the flow. Preserve the attempt limit, delays and stopping conditions. Never substitute another edition or article. A transport halt or unexpected error preserves the partial receipts and precludes an automatic restart. An incomplete acquisition is not an eligible scored series under this plan.

## Data separation

Check each article using the [same rules](FORMAT.md) as the pilots. Keep the source locator, XML digest, license, bibliographic signatures, paragraph numbers and cited work links privately. Retain no XML, abstracts, author names or readable text. Encode relevant words by their integer order of first appearance within the review. Retain equality classes for singular forms and character four-grams, discarding all vocabularies. These numbers preserve within-article comparisons. They are not anonymous in an information-theoretic sense, so keep the sequences private and in separate files from the links.

At receipt, neither score a title nor compare it to a context. The [projection](coding.py) uses only the word grouping operations in the [earlier implementation](../citation-feedback/similarity.py). Verification checks file, range and relationship invariants. It cannot independently reconstruct a discarded XML version. [Agreement tests](test_local_covariates.py) of the integer calculation with the old string implementation use synthetic text only.

## Before scoring

Check the candidate reference identities against historical articles, earlier cited works, the review sources and the pilots. Check sharing of journals, author signatures and titles across roles. Establish sample capacity using the structural projections only. Freeze a disjoint assignment, endpoints, equal information budget and procedure for unsuccessful offers before computing any retrieval similarity in this corpus. Scores from the heading experiment must not determine the choice of settings. The local writers will not receive these articles, projections or labels.
