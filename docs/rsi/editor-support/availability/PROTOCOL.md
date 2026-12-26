# Can a new citation archive supply independent questions?

The [original report](https://academic.oup.com/database/article/doi/10.1093/database/bax040/3866793) describes citation lists for 300 protein topics. Human curators selected articles for two categories. An unlisted reference has no explicit negative assessment. The number of annotations overstates the number of distinct references whenever records recur.

## Scope

Audit the anonymous question and article numbers in supplementary tables 4-a and 4-b only. Prior checks established availability, filenames, sizes, numeric field layout and the TREC header. The archive checksum is 5ab00c920b5e79f8647747cf6fe10a823d2a29a3b081c48f2f515d99bf5e8311. Do not read the query list, other supplementary material, assessment grades, protein identities or article texts. No per-question output or article identifier will be published. No ranks or decisions will be scored.

## Counts

Take the first and third fields, count unique pairs within each category and pool on the anonymous question number across both. This last calculation assumes aligned indices. Also show each category on its own. Count shared articles and connected components over the original questions, joining any two that share at least one identifier. Missing questions contribute no evidence. Do not split connected topics across calibration and evaluation.

Compare article identifiers with the [previous historical inventory](../../decision-signal/availability/README.md), extending it with all numeric article identifiers of the two reserved collections regardless of eligibility. Use their cached identifier projections and title hashes alone. Exclude overlaps and any article associated with multiple questions in the pooled archive. For remaining identifiers recover only normalized title hashes through the previous metadata procedure. Exclude missing hashes, matches anywhere in that combined historical inventory and duplicate hashes within the remaining set. Alternate versions, missing historical titles and relationships between articles can survive this screen.

Report the number of nonempty questions, and counts with at least 3, 6, 9, 18, 36 and 90 distinct references. Nine tests whether one could allocate one selected article to each of nine pools, 18 and 36 ask for two or four, and 90 is the maximum number of selected positions among nine top-ten lists. None of these is a claim of statistical power. Also count the number and largest size of components represented by the remaining questions at each threshold. Preserve the full graph when filtering. The source has no complete set of candidate rejections. This calculation cannot establish the usefulness of the screen or qualify the archive as a confirmatory task.
