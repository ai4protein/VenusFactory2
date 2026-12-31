# How many unexposed articles were available?

The first [screen](COVERAGE.md) retained 110 of 697 articles. It left 13 in the original BioRED test set and four in the CRAFT transfer collection. These two small samples are inadequate for a primary test of learning across generations and collections. We did not request models, score predictions or reassign articles on the basis of this screen.

The first matching historical source determines the exclusion column. The last column counts articles with matches in multiple exclusion categories and overlaps the other columns.

| Source | Input | Catalogue | First input | Second input | Additional screen | Retained | Multiple |
|---|---:|---:|---:|---:|---:|---:|---:|
| BioRED training | 400 | 9 | 77 | 112 | 134 | 68 | 127 |
| BioRED development | 100 | 1 | 23 | 30 | 21 | 25 | 34 |
| BioRED test | 100 | 1 | 27 | 32 | 27 | 13 | 41 |
| CRAFT | 97 | 0 | 63 | 0 | 30 | 4 | 49 |
| Total | 697 | 11 | 190 | 174 | 212 | 110 | 251 |

No pair within the intake matched. No source article, sampling frame, pilot or cited reference from the citation work added a match. Counting each historical category separately gave 11 catalogue, 191 first input, 178 second input and 463 additional matches. Earlier identity sources include retrieved metadata for papers that never became tasks. The screen therefore controls for exposure more broadly than reuse in an experiment.

The two runs of [screen_index.py](screen_index.py) traversed 7,470,000 and 7,560,000 positions in the two input groups on each run. They gave identical [counts](identities.json) and private identity tables. Input and software commitments are in [identities.lock](identities.lock). The summary and roster SHA-256 values are `5c8abf8d31c22a22cd4accae88f2616691db4f572f9cf19665207cd4ea7fc7d7` and `038f50bd06ec7ba10ac9c38c9cd8899e5c0c984c5dae27b9ff98b36dc9041c31`. This is a repeat with the same implementation. The historical collections remain local.

The 697 original records will remain in the exclusion inventory for any additional sample. Expansion requires new sources and the same historical checks. The choice to expand was made using identity counts alone.
