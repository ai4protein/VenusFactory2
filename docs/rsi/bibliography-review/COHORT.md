# Development cohort before scoring

All counts here precede scoring. The [first pass](first_pass.json) requested links for 3,230 of 10,000 candidate questions. The second source left 3,229 eligible after identity reconciliation. The [allocation](assignment.json) used 2,525 questions across 1,709 journal signatures, with 13,350 author keys. The other 704 eligible questions did not enter the balanced panels. A journal counted when assigning a block need not have a question left after thinning.

| Panel | Journals assigned | Used | Blocks | Questions per block | Candidate rows | Seedless | Empty neighborhoods | Empty slots |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2012 fitting | 192 | 397 | 1 | 397 | 2,226,505 | 13 | 20 | 100 |
| 2012 G1 | 578 | 800 | 80 | 10 | 4,287,422 | 38 | 45 | 225 |
| 2014 G2 | 423 | 560 | 80 | 7 | 2,973,158 | 26 | 45 | 225 |
| 2016 G3 | 311 | 400 | 80 | 5 | 2,156,497 | 23 | 33 | 165 |
| 2018 G4 | 229 | 240 | 80 | 3 | 1,392,683 | 22 | 32 | 160 |
| 2020 G5 | 112 | 80 | 80 | 1 | 457,275 | 6 | 10 | 50 |
| 2020 diagnostic | 55 | 48 | 48 | 1 | 182,352 | 7 | 8 | 40 |

The [blind bank](blind.json) contains 13,675,892 candidate rows, including repeated items across questions. There are 193 empty neighborhoods. All other neighborhoods supply at least five items. The five generation panels have 10,400 scheduled slots of which 825 cannot be filled. Changing support and sampling variability as the calendar advances are plausible alternatives to any apparent generational trend. In particular, a single additional hit on any of the final year's developmental blocks changes that block's gain by 20 per 100.

The common diagnostic has 240 allocated and 200 fillable slots, with 12 lower episodes and one upper sequence. The average and maximum possible differences among the twelve raw rankers from their list disagreements are 59.63 and 83.33 hits per 100. Neither is a measured gain. With 120 slots in the second half of the diagnostic, even the nominal two-hit difference per hundred corresponds to only 2.4 hits. This is a small mechanism check.

## Evidence boundary

The study uses indexed link membership. The entire study review inventory is excluded as referenced items, but ordinary cited articles may recur across questions and years. A fixed time cutoff limits source publications. The database itself is a retrospective snapshot. Disjoint metadata signatures alone cannot establish independence. No later-year outcome is available for selecting this design.

The public records include [question identities by batch digest](identity_requests.json), [source review receipts](background_requests.json), [paired projections by digest](question_requests.json), panel totals and the numerical protocol. Individual projections and held links are private. The first screen returned all 10,000 requested PubMed records across 100 batches. The background returned 40,000 records across 272 batches. The question projection made 23 requests. One of 3,230 records was absent. No substitution was made. Receipt validity and an independently computed split can be checked locally. A response digest alone cannot recover the discarded original response or verify what the provider returned to another user.
