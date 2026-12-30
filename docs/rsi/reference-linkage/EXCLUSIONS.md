# Keeping reviews and referenced works separate

Choose the population on structural evidence only. Do this before opening any article-local word codes. A source review contributes at most one journal unit. The reference lists may contain the same works even when the reviews are unrelated.

## Historical matches

For every eligible source and every reference candidate, test available normalized title, ASCII title, MED, PMC and DOI signatures against the [full identity screen](HISTORY.md). Require the same file counts and earlier catalogue commitments. Also test the [older lookup tables](../citation-feedback/COVERAGE.md) and the recovered PubMed identifiers. Include the initial 4,618 positions, the two pilot rosters with their extracted work identities, and all 542 new metadata positions in the exclusions for cited titles. Use available fields. A missing bibliographic identifier reduces sensitivity to overlap. The matching procedure cannot exclude undocumented versions, related articles or every previous appearance of a title.

Unite all aliases of each candidate work transitively. Drop a candidate if its component contains a source review, any pilot identity, a historical match or another candidate position, including positions in different articles. Remove every affected candidate before counting the available citations. This deliberately disfavors papers cited in multiple reviews. It changes the population of candidate titles and makes the correspondence test more restrictive. Keep a separate count for each overlapping reason.

## Sources and venues

Drop a source if a newly observed alias links it to historical material, another source or the pilots. Merge journal components when additional serial numbers in article XML link them. Exclude any component joined to the pilots. Exclude exact matches to pilot author signatures. Flag earlier author signatures available from the bibliographic inventories for sensitivity reporting. Earlier author coverage is incomplete. It does not include an examination of the assignments of the study currently generating proposals.

Consider only reviews with at least 12 remaining reference titles and one or more remaining linked paragraphs. Report all causes of exclusion before the final assignment. A separate assignment protocol will limit each journal component to a single role. No deployment or publication decision follows from these counts.
