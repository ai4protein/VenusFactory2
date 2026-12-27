# Repeated opportunities to correct decision errors

The fixed voting rule made each kind of error in consecutive rounds across at least nine of twelve development sequences. A larger common set of proposals therefore meets the [predefined coverage criterion](PLAN.md) on these records. We have not tested a learner here. The only rule evaluated for the outer decision admits a proposal when A is positive and keeps it when A plus B is positive.

The [previous matched analysis](../matched-votes/README.md) asked if an actual later submission had another opportunity to correct a particular kind of earlier error. It lacked such opportunities for two of the three actions. This analysis asks a different question. If we offer many candidates to a fixed judge in each round, how often can we observe the same type of error in successive rounds on disjoint journals and disjoint proposals?

## Accounting

There were 336 logical entries from G2 through G5. Removing 92 shared references leaves 244 actual calls. All nine delivery failures remain in the [ledger](../venue-editor/ledger.json) and [exclusion list](exposure.json). None was replaced. The 235 valid changes had 63 distinct parent programs and 235 distinct child programs by canonical JSON. The five collections contained 58, 62, 40, 38 and 37 proposals. They were grouped by original proposing path, independently of their original generation. Each of twelve sequences evaluated the same proposals on a different set of journals. There were 360 development journals and 2,820 decisions. No assessment files, new requests or additional model tokens were used.

| Action | Votes | Terminal benefit | Terminal harm | Tie | Errors | Sequences with consecutive errors | Range after removing one source |
|---|---:|---:|---:|---:|---:|---:|---:|
| Reject | 1,370 | 761 | 601 | 8 | 761 | 12 | 12–12 |
| Withdraw | 214 | 109 | 105 | 0 | 109 | 9 | 8–9 |
| Accept | 1,236 | 636 | 578 | 22 | 578 | 12 | 12–12 |

Benefit and harm are strict signs of the incremental return on C. These definitions measure terminal mistakes and omit the cost or benefit of the trial period. A sequence counts once per action if at least one error of that type occurs in each of two adjacent rounds. For the four pairs of consecutive rounds, counts were 12, 12, 12, 12 for rejection, 7, 3, 3, 3 for withdrawal and 12, 10, 10, 12 for acceptance. Positive and negative terminal returns were both represented in all twelve proposing paths for every action. Each deletion removes the proposals from one original source without reallocating other proposals or journals.

The prevalence of repeated errors is partly a consequence of the number of opportunities per round. The rule never changes, and the same proposals are used across sequences. Some original requests had access to feedback from these development journals. The counts cannot be treated as independent replicates, estimates of power or evidence of learning. An independent evaluation would have to separate the information in earlier outcomes, the benefit of carrying over an improved decision rule, and any improvement in the procedure that updates it.

## Reproduction

From this directory with the repository's `src` on `PYTHONPATH` and NumPy installed, run `python -B -m unittest discover -s .`. [The vectorized implementation](opportunities.py) verifies the registered development data and the sealed ledger and reproduces [the full record](exposure.json). [The second implementation](check_exposure.py) uses scalar arithmetic and a separate allocation, voting and counting procedure. Run `python -B -S check_exposure.py` for all of its counts without external packages. [The comparison](test_crosscheck.py) verifies the three action strata and all twelve leave-one-source-out results.
