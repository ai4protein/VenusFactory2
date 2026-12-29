# What can a later audit change?

## Question

An installed decision rule can govern the choice of its own successor.
In the [previous study](../reviewer-upgrades/README.md), an installed pair
and its predecessor kept the same four audit articles on each revisit.
No active gate restored a predecessor, even when a restoration would have
reduced later loss. We want to isolate a condition for learning to use this
action. Do fresh observations after installation change a gate's ability
to detect errors? Can an author improve that response across generations
using its own history? The previous 194 journals are for diagnosis only.

The new task is to recover an author's bibliographic citation from a
masked passage and the article's own reference titles. An explicit
[JATS cross-reference](https://jats.nlm.nih.gov/publishing/tag-library/1.4/element/xref.html)
specifies the recorded target. Citation contexts have also been extracted
at scale in [OpCitance](https://www.nature.com/articles/s41597-023-02134-x).
Here the target is a recorded document link. Its recovery cannot certify
the truth of the passage, the suitability of a reference, or the quality
of a biological discovery. Only document-level retrieval and decisions
about the retrieval procedure are in scope. Neither the writers nor the
public releases receive article text, identifiers or subject details.

## Inventory before collection

Use the [Europe PMC REST search service](https://www.ebi.ac.uk/europepmc/webservices/rest/)
to count English MED open-access articles for each year 2016 to 2025 by
first publication date. The title must include protein, proteins,
proteome, proteomes, proteomics or proteomic. Require a CC BY filter
and indexed full text. Also count review publication types within
each annual search. These are two nested counts, not disjoint samples.
The precise expressions are in [inventory.py](inventory.py).

Count requests use a one-record page. Read only the total. Keep
receipts, digests, timestamps and failed attempts, including interruption
markers. Use one client with a minimum interval of 0.65 s between starts,
a bounded response size and at most three attempts per request. A
permission or rate denial stops the client. Do not bypass such denials.
Record any change in protocol before further collection. Do not view
individual predictions or select dates using any model result.

A later protocol must specify overlap checks against old sources, journal
assignment, full-text retrieval and references, development eligibility,
and how to reserve new data without seeing terminal labels. Successive
observations must be disjoint, and the new and reused evidence conditions
must have equal numbers of comparable opportunities. Keep all failed
branches. Do not promote any learned rule to the live service.
