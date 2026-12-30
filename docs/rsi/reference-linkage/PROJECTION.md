# Computing the questions

Two independent private 256-bit draws determine all [panel positions](PLACEMENT.md). Their digests appear in `draws.lock`. The drawing algorithm hashes canonical JSON arrays consisting of `citation-panel-v1`, the lower-case hexadecimal seed, a purpose, coordinates and an index. Sort by SHA-256 in ascending order. The coordinates for contexts and distractors are the review position, those for candidate order also include the context position. Use topic, history number and role when shuffling a set of questions by the pair of review and context positions. See [panels.py](panels.py) for the exact array layout.

Choose the requested distinct links first. Their cited titles belong to the panel. Sample the other titles from the eligible references in that same bibliography. Each question has an independently permuted list of the same 12 titles within that review. In the conditioned candidate set, a target can be a distractor for another question. The study tests discrimination within such panels and cannot estimate recall over an open corpus.

The public record of a question has two entries. The first is the zero-based position of the recorded title. The second is an array of 12 rows of 12 integer similarities in option order. Feature order follows [the original implementation](../citation-feedback/similarity.py). Compute scores on the same panel of 12 and divide each column by its maximum, rounding to millionths. A zero column remains zero. The feature code receives the context, selected options and citing title as local equality classes, without a target index. It has no policy or evaluation results.

## Separation

1. Commit the method and placement, the seed commitments and the projection commitment before calculating any features.
2. Only support reviews can be projected during decision construction. Verify the randomized draws and all feature values in a separate process using [a second implementation](panel_check.py). The projection receipt includes commitments to both the selected positions and the numerical data.
3. Complete and commit all decision records. Their independent replay must agree on all fields, not just chosen actions. Opening the evaluation projection requires the hash of that replay and consistency of all 24 records with their committed ledger.
4. Construct the evaluation questions in an independent process that only loads the reserved reviews' word classes. Follow with the second computation in a separate process and require byte identity. All subsequent scoring uses the numerical questions only.

The guards prevent accidental cross-stage reads in these scripts. They do not provide cryptographic isolation from the machine operator. Neither the raw article text, the local word labels, article or author signatures, nor the random seeds are part of the analysis release. The public inputs permit exact replay from numerical questions onward. Independent verification of the original article selection requires the dated source snapshots and private assignment keys.
