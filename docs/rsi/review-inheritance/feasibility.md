# Can the trials distinguish better decisions?

The [main analysis](results.md) fixed admission and measured the consequences of changing a review rule for other proposed rules. Its two-period loss has an observable upper bound on improvement for a given sample. Write b for trial admission, c for continuation and z for the final gain. Under identical admission, a perfect reviewer could continue exactly when z is positive. Relative to a reference decision c, the maximum saving over N opportunities is

```text
sum(b * (max(z, 0) - c*z)) / (200*N)
```

This bound allows a decision based on a future outcome. If only the supplier fold and the observed pair (x, y) are available, the best retrospective lookup must make the same decision on all such matches. For each key, the smaller of summed positive gains and absolute summed negative gains is unavoidable. The [descriptive calculation](headroom.json) yields this additional floor of 0.002629 points on the 2009 indexing panel. Relative to ordinary G1, the best possible saving for this information set is 0.005318 points. The empirical floor is zero on the expert panel. These are sample diagnostics. A fitted rule has no access to the future outcomes used to derive them.

## A smaller unit of decision

After the primary evaluation, we examined whether a change to the literature ranking itself could support a more informative test. Each of 15 alternative title rankers competes against the first ranker on three consecutive pools. Use each of the three ordered triples once. With x, y and z defined directly by the differences in top-ten credit, try for x > 0 and continue for x + y > 0. Compute the maximum saving above for that fixed rule. No proposal or learned policy is evaluated. The data have already been examined. These numbers measure design feasibility only.

| Exposed sample | Groups | Offers | Tried | Groups with positive z after trial | Groups with negative z after trial | Maximum saving, pp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2025 citations | 89 | 24,030 | 10,921 | 89 | 88 | 0.394507 |
| 2024 citations | 89 | 24,030 | 10,440 | 89 | 88 | 0.297545 |
| 2008 indexing | 102 | 27,540 | 1,748 | 46 | 24 | 0.022876 |
| 2009 indexing | 91 | 24,570 | 1,502 | 42 | 28 | 0.026659 |
| 2006 passage judgments | 27 | 1,215 | 65 | 2 | 3 | 0.082305 |
| 2007 passage judgments | 36 | 1,620 | 240 | 8 | 9 | 0.148148 |
| Expert relevance | 53 | 14,310 | 331 | 5 | 2 | 0.000699 |

Citations have more scope for improvement than shared indexing on these panels. The two historical passage panels illustrate why the upper bound alone is insufficient. Substantial losses can be concentrated in few topics. The expert panel still fails both checks. A different decision unit changes the question and cannot repair the earlier result.

## Implications for the next test

Use development evidence to estimate attainable savings, between-topic uncertainty and concentration before collecting a new generation. Require both signs after admission and enough independent topics to detect a prespecified effect in the presence of correlated rankings. Keep retrieval judgments and citation prediction separate. Record a low-information evaluation as inconclusive, without replacing the endpoint or selecting new trials by terminal outcome. Preserve the comparison with always continuing and the test from a shared starting rule. To test learning from mistaken outer reversals, the selector itself must be allowed to change and receive delayed evidence before a subsequent decision.

[Source](audit/direct_feasibility.py) · [Complete counts](audit/direct_feasibility.json)
