# External evaluation of frozen revision histories

Courtesy of the U.S. National Library of Medicine. These are historical indexing records. More recent information may be available. No endorsement is implied.

## Question and population

This separate, prospective test asks whether access to matched feedback during revision predicts better use of subsequent feedback on other papers. The [96 revision requests](ORIGIN.md) are complete. We evaluate the 24 existing histories at generations 0 through 4. We will make no additional inference calls, reopen none of the earlier late labels and generate no fifth wave. The design was made after delivery status was known. Each of eight blocks contains three histories and four attempted revisions per history.

The unit is a journal component in the existing corpus of protein literature. The outcome is bibliographic linkage accuracy. It measures how well a collection of decision rules identifies a publication from indexed headings. It cannot establish improvement in the quality of biological hypotheses. Any inference about self-improvement applies to a bounded policy language and a particular historical corpus. No change to a deployed policy follows from the outcome.

## Feasibility and exclusions

Use the two historical sampling frames and all exclusions in the [prior identity design](../journal-transfer/IDENTITY.md). Verify both earlier panel rosters and reconstruct the most recent allocation of 661 components. Authenticate the retained identity and token projections of all 7,470,000 records. Do not access old permutations, private messages or outcome files. Keep the same years, language, title, manual indexing, protein heading and author criteria. Retain the rules for alias conflicts, prior inventories, article reuse, repeated identifiers and repeated normalized titles.

Use only 2001 through 2006. Of 61,458 articles that survived the earlier identity screen in those years, remove 3,864 previously assigned records and another 19,799 with a matching author signature from the full 661-component roster. The 56,789 recovered author signatures include all its components, irrespective of whether the original experiment reached them. Earlier rosters and inventories have already been excluded. This leaves 37,795 eligible records. A signature match is an operational exclusion criterion. Absence of a match cannot establish that two authors are different people.

The [count pilot](capacity_pilot.py) considered only identities, years and reservations. It found six candidate journals without a prior panel assignment and none with enough nonconflicting author signatures. Allowing earlier journal identities yielded 305 candidate journals with at least 24 records and 256 complete components. All 256 journal identities appeared in the last roster. This is a transfer test on new articles within familiar journals. It does not sample previously unseen journals.

## Assignment before sampling positions

Order the 305 components by the existing deterministic priority function with purpose `external-journal-audit`. Within each component, use the existing sampling priority and assign the first 24 articles that have no overlapping signatures within or across selected components. Reserve signatures only on success. Follow the previous chronological split, deterministic tie breaking and within-panel query order. The pilot identified 66 components with a strict year separation between panels. Allow tied years throughout. Require exactly 256 components, 6,144 distinct article offsets and 32,039 distinct author signatures, including the pilot counts for every exclusion and boundary. A mismatch stops the analysis.

Classify a component as represented if the same identity was among the 20 fitting or 384 teaching and assessment components that preceded the four generations of writing. This comparison uses the published roster and the frozen order alone. A previously assigned component outside these 404 can still occur in other bibliographic studies.

Choose 24 adaptation journals by prioritizing represented components, with the existing ordering function and purpose `external-transfer-support` to break ties. Preserve the largest possible set of components outside the fit and four teaching waves for a descriptive sensitivity analysis. Divide the adaptation journals, in order, into four consecutive batches of six. Order all remaining components with purpose `external-transfer-target`. Use all 232 for the primary comparison. Journal identifiers, historical roles, year separation and allocation indicators must be withheld from the decision rules.

The count pilot informed the sample size and calendar. Lock this assignment rule before recovering the representation strata. Lock the complete analysis and the exact roster before drawing positions. A failed arithmetic, source or isolation check blocks further disclosure. No sensitivity analysis can replace the full comparison.
