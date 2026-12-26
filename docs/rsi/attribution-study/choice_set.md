# How much can changing admission alone achieve?

This diagnostic was designed after seeing the primary results. It reuses the 80 outcome families. For each pair, compare the higher of the two recovery fractions with that of the original provider. If neither candidate reaches the original ranking, no decision between them can recover the difference. If a candidate does better, that difference is available to a perfect selector. The same later labels define and evaluate both upper bounds. They are unattainable benchmarks for a decision maker without those labels.

| Later panel | Original strictly better than both | At least one alternative better | Equal best recovery | Loss from excluding the original, pp | Gain available above original, pp |
|---|---:|---:|---:|---:|---:|
| Full | 235 | 102 | 783 | 4.246 | 1.978 |
| Removing shared articles | 237 | 110 | 773 | 4.452 | 3.020 |

Each row contains 1,120 repeated comparisons. The two means include zero for all other cases. In the full panel an unrestricted choice among the original and both alternatives could improve on the original by at most 1.978 percentage points on average. Restricting the choice to the two alternatives forfeits 4.246 points of recovery relative to that ceiling. The restricted ceiling is therefore 2.268 points below the original ranking.

This identifies two distinct questions for a new study. Does a procedure retain a strong initial method as an option throughout its search? Conditional on access to that method, can it select improvements frequently enough to offset any remaining harmful changes? A future comparison should give all policies the same access to the initial method. This observation cannot establish the value of such a change on new questions.

Reproduce the counts and averages from the project root with the following Python code.

```python
from scripts.evidence_lab import run_attribution as r
from fractions import Fraction as Q
from statistics import mean
for file in ("cohort.json", "purged.json"):
    fam, _, late, _ = r.split(r.read(r.BASE / file)["rows"])
    gaps = []
    for _, _, name in r.groups(late, "test")[0]:
        s = [mean(Q(a["hits"][i], a["gold"]) for a in fam[name]) for i in range(9)]
        gaps.extend(max(s[i], s[j]) - s[0] for i, j in r.pairs(True))
    print(file, len(gaps), sum(d < 0 for d in gaps), sum(d > 0 for d in gaps),
          float(100*mean(max(0, -d) for d in gaps)), float(100*mean(max(0, d) for d in gaps)))
```
