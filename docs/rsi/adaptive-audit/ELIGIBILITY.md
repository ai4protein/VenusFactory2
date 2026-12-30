# Identity and eligibility before article assignment

The four earlier linkage rosters assigned 12,480, 19,680, 15,864 and 6,144 articles. These counts include unused articles and assignments whose outcomes remain unavailable. Each roster is pinned by its content digest. The first two use offsets within the original samples. The next two use offsets within their concatenation. We require 54,168 distinct positions in this combined frame and recover the recorded sets of author signatures. A signature can match different people or fail to match the same author. Removing exact matches reduces observable dependence without establishing author independence.

The [identity program](past_identity.py) reads the historical source projections and earlier article inventories. Historical answers, messages, and the terminal observations from the interrupted experiment are excluded. Private sampling records and the [earlier inventory](../citation-feedback/COVERAGE.md) support exclusion. Their scope does not identify every record a model might have seen in pretraining.

## Ordered exclusions

Apply the following rules to the new preliminary sample after [date and subject screening](SAMPLE.md). Retain the number excluded at the first applicable rule. Count overlapping identity fields separately.

1. Exclude articles with multiple available PMC or DOI keys.
2. Exclude a match to an available author signature in a previous linkage roster or the earlier citation sample.
3. Exclude earlier citation identities including their available DOI, title, record and archive identifiers. Compare the calendar pilot identifiers directly with the candidate PMIDs in the same digest format.
4. Exclude identities repeated anywhere in the new 84 files or the older 249 files. This includes ineligible rows. Check PMID, PMC, DOI and both normalized title keys. Remove both members of a candidate pair. Use disjoint position numbers for historical matches.
5. Apply the prior article and probe inventory. Preserve the fields that account for exclusions.
6. Keep every remaining candidate for allocation by journal component. Publish the counts by year and period.

## Journal identity

Link journals by available NLM identifiers, serial numbers and normalized journal names, including aliases from ineligible rows. Finish all alias unions before reading a journal's prior allocation status. A component is outside the prior allocations when it is absent from all four earlier panel rosters. This designation allows a journal to have appeared in a source file or an unrelated historical inventory.

The private record for assignment consists of the journal component, an indicator of prior allocation, source positions, issue years and author signature keys. It contains no ranking scores, proposed programs or evaluation results. Count journal components with 24 or more eligible papers before removing author conflicts within and between journals. These counts describe capacity. They cannot establish the number of complete independent panels. The allocation stage will precede retrieval scoring.
