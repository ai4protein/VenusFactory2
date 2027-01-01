# Do later programs learn more from four new observations?

Across five generations, neither Europe PMC assessment established sustained
improvement in learning from four observations or in judging proposed changes.
With correctly paired feedback, the full procedure reduced mean Brier loss
from 0.102340 to 0.090511 on full-text flags but increased it from 0.137813
to 0.139465 on supplement flags. When all reviewers faced the same options,
mean decision loss rose slightly on both tasks.

[How to reproduce the results](READBACK.md) · [What changed after G3](AFTER_G3.md) · [Mistakes and reversals](DECISIONS.md) · [Individual decisions](EXAMPLES.md) · [Crossref assessment](../deposit-coverage/RESULTS.md)

## What was tested

The writer revised [six numerical functions](PROGRAMS.md) after each of four
waves of feedback on supplement flags. Each of 12 blocks started with one
draft. Three continuations received correctly paired results, results shifted
between journals, or no report. All had the same number of requests and the
same limits. Their token totals differed. All 156 requests produced valid
programs, using a recorded 5,042,387 tokens. The [usage record](USAGE.md)
includes reconnects, unconfirmed provider settings and the changes to each
function.

Each [assessment journal](SAMPLE.md) supplied four earlier observations and
four later articles. No assessment journal supplied feedback for writing.
The supplement task includes articles with indexed full text. The separate
full-text task tests transfer to a different field and different journals.
The [first four observations](observations.json) were visible in sequence.
The [later flags](outcomes.json) were unavailable until the decisions and
their independent reconstructions agreed.

| Flag | Journal groups | Earlier positives | Later positives | All eight absent | All eight present | Mixed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Supplements | 82 | 223/328 | 235/328 | 6 | 24 | 52 |
| Full text | 133 | 213/532 | 236/532 | 48 | 39 | 46 |

The last three columns describe uniformity within journals. We added this
description after observing the outcomes. Of the later flags, 75 of 328
for supplements and 76 of 532 for full text differed from the first observed
flag in the same group. Each article contributes to many evaluations. The
38,700 combinations of journal, block, condition and generation share
these observations.

## Which claims met their requirements?

The [analysis plan](COMPARISONS.md) distinguishes learning from four
lookups (RQ3), choice on identical options (RQ4) and performance of the
procedure in use. It specifies a margin of 0.002 for the primary gains,
with separate conditions for the slope, late improvement and adjacent
changes. A claim requires every comparison in its row. The last column
counts unmet requirements that the [bounds on the forecasts](ATTAINABLE.md)
had left unresolved. None of the six rows met every requirement.

| Outcome | Family | Required | Met | Ruled out in advance | Other unmet |
| --- | --- | ---: | ---: | ---: | ---: |
| Supplements | Learning | 19 | 1 | 0 | 18 |
| Supplements | Choice | 9 | 5 | 2 | 2 |
| Supplements | Procedure | 9 | 2 | 0 | 7 |
| Full text | Learning | 19 | 7 | 0 | 12 |
| Full text | Choice | 9 | 3 | 4 | 2 |
| Full text | Procedure | 9 | 5 | 0 | 4 |

We used 50,000 paired resamples per task, drawing writing blocks and journal
groups independently. Intervals are pointwise 95% percentiles conditional
on the fitting data, teaching sequence and writing experiment. An isolated
interval does not establish a family of claims.

## Performance over five generations

The table uses correctly paired feedback. Loss is the mean squared error
of a probability. Lower is better except for **A**, the reduction in loss
from four lookups. **C** and **D** use the latest draft before and after
the four observations, so **A = C − D**. **J** measures four choices on
identical options. **E** measures the final forecasts when an accepted
program also decides on the next proposal. Each later checkpoint for E
permits one additional offer.

| Outcome | Mean score | G1 | G2 | G3 | G4 | G5 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Supplements | Before adjustment | 0.195310 | 0.194012 | 0.194969 | 0.204957 | 0.196865 |
| Supplements | Conditional forecast | 0.137813 | 0.137468 | 0.138824 | 0.142195 | 0.139906 |
| Supplements | Benefit from four lookups | 0.057497 | 0.056543 | 0.056145 | 0.062762 | 0.056959 |
| Supplements | Common options | 0.158915 | 0.159406 | 0.159117 | 0.159313 | 0.159336 |
| Supplements | Full procedure | 0.137813 | 0.138013 | 0.138074 | 0.138246 | 0.139465 |
| Full text | Before adjustment | 0.246559 | 0.248494 | 0.248501 | 0.245982 | 0.247384 |
| Full text | Conditional forecast | 0.102340 | 0.099098 | 0.101421 | 0.087116 | 0.096982 |
| Full text | Benefit from four lookups | 0.144218 | 0.149396 | 0.147080 | 0.158867 | 0.150401 |
| Full text | Common options | 0.138698 | 0.140098 | 0.139097 | 0.137158 | 0.139238 |
| Full text | Full procedure | 0.102340 | 0.099132 | 0.097044 | 0.091406 | 0.090511 |

For full text, the slopes for both A and the reduction in D were positive
with lower interval limits above zero. Both lost ground from G4 to G5.
For supplements the larger observed improvement from four lookups at G4
coincided with a worse initial forecast. The [exchanges of functions](AFTER_G3.md)
separate the effect of that starting point from the adjustment after each lookup.

## Paired differences at G5

A positive difference always favors the G5 program with correctly paired
feedback. For A subtract the comparator from G5. For each loss subtract
G5 from its comparator. Displaced and withheld refer to the other
continuations at G5. The last column counts positive block means.

| Outcome | Measure | G5 versus | Gain | 95% interval | Positive blocks |
| --- | --- | --- | ---: | ---: | ---: |
| Supplements | A | G1 | −0.000538 | [−0.004718, 0.003471] | 4/12 |
| Supplements | A | G3 | +0.000814 | [−0.005994, 0.007334] | 8/12 |
| Supplements | A | Displaced | +0.003748 | [−0.006749, 0.015123] | 8/12 |
| Supplements | A | Withheld | −0.000519 | [−0.004323, 0.003132] | 6/12 |
| Supplements | D | G1 | −0.002093 | [−0.004259, −0.000236] | 2/12 |
| Supplements | D | G3 | −0.001081 | [−0.006674, 0.004406] | 5/12 |
| Supplements | D | Displaced | +0.008837 | [−0.001272, 0.019785] | 11/12 |
| Supplements | D | Withheld | −0.002094 | [−0.004062, −0.000429] | 0/12 |
| Supplements | J | G1 | −0.000421 | [−0.001107, 0.000222] | 3/12 |
| Supplements | J | G3 | −0.000219 | [−0.001016, 0.000572] | 6/12 |
| Supplements | J | Displaced | +0.003887 | [0.001702, 0.006506] | 12/12 |
| Supplements | J | Withheld | +0.000188 | [−0.000444, 0.000844] | 9/12 |
| Supplements | E | G1 | −0.001652 | [−0.003139, −0.000390] | 0/12 |
| Supplements | E | G3 | −0.001390 | [−0.003117, 0.000025] | 1/12 |
| Supplements | E | Displaced | +0.014250 | [0.003591, 0.027872] | 12/12 |
| Supplements | E | Withheld | −0.001734 | [−0.003134, −0.000476] | 0/12 |
| Full text | A | G1 | +0.006183 | [−0.000150, 0.012157] | 10/12 |
| Full text | A | G3 | +0.003321 | [−0.003231, 0.010545] | 6/12 |
| Full text | A | Displaced | +0.031237 | [0.021229, 0.042229] | 12/12 |
| Full text | A | Withheld | +0.000478 | [−0.005210, 0.006201] | 8/12 |
| Full text | D | G1 | +0.005358 | [−0.000452, 0.011169] | 10/12 |
| Full text | D | G3 | +0.004438 | [−0.001545, 0.011800] | 8/12 |
| Full text | D | Displaced | +0.030792 | [0.020636, 0.042015] | 12/12 |
| Full text | D | Withheld | −0.000544 | [−0.004746, 0.003773] | 7/12 |
| Full text | J | G1 | −0.000540 | [−0.003768, 0.002501] | 5/12 |
| Full text | J | G3 | −0.000140 | [−0.001655, 0.001484] | 6/12 |
| Full text | J | Displaced | +0.020317 | [0.012992, 0.028485] | 12/12 |
| Full text | J | Withheld | −0.002040 | [−0.004635, 0.000083] | 2/12 |
| Full text | E | G1 | +0.011829 | [0.007407, 0.017526] | 12/12 |
| Full text | E | G3 | +0.006533 | [0.004096, 0.009561] | 12/12 |
| Full text | E | Displaced | +0.031024 | [0.019420, 0.044159] | 12/12 |
| Full text | E | Withheld | +0.002161 | [0.000057, 0.004288] | 8/12 |

G5 beat displaced feedback on mean decision loss in all 12 blocks on both
tasks. The comparison with no report was much smaller on supplements and
favored no report on full text. Neither comparison with G1 supported a
reduction in decision loss. The [record of choices](DECISIONS.md) separates
wrong installations, refusals and returns. In the active G5 sequence,
[removing the explicit error signal](CREDIT.md) from a single update
after a mistake changed one subsequent choice on supplements and none
on full text. The program could still use the magnitude and sign of a gain.

## Does control by later reviewers add value?

The same drafts can be evaluated with different procedures for choosing
among them. The table reports terminal losses at G5. The G1 reviewer
retains authority over the full sequence. The prior-loss rule selects on
the completed observations. The last two columns update a pooled probability
with a [fixed or fitted prior size](FORECASTS.md).

| Outcome | Active | G1 reviewer | Prior losses | Latest draft | Fixed update | Fitted update |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Supplements | 0.139465 | 0.139090 | 0.138435 | 0.139906 | 0.143871 | 0.144571 |
| Full text | 0.090511 | 0.091599 | 0.090845 | 0.096982 | 0.095965 | 0.083173 |

* On supplements the active procedure trailed both G1 and the withheld
  history in all 12 block means. Its mean loss was lower than that of the
  fitted update, but higher than that of selecting by prior losses.
* On full text it beat the initial procedure in all 12 blocks. Relative to
  the same proposals reviewed by G1, the gain of 0.001088
  [0.000183, 0.002191] fell short of the planned 0.002. Its gain over
  selection by prior losses was 0.000334 [−0.001328, 0.002104].
  The fitted update had lower mean loss, with an active gain of
  −0.007338 [−0.015006, 0.000873] relative to it.

The [mean scores](means.csv) include all forecasts and interventions.
The [74 comparisons](comparisons.csv) include slope and adjacent changes,
omissions of each writing block and sensitivity to byline matches. The
[measurement guide](MEASURES.md) gives the exact arithmetic.

## Sensitivity and scope

Omitting one writing block at a time left the G5 gain over G1 in E
between −0.001765 and −0.001393 for supplements and between +0.010364
and +0.012641 for full text. Excluding journals with a repeated byline
string between early and late articles left 55 and 91 journals, with
corresponding gains of −0.001676 and +0.009958. Additionally excluding
matches with the development material left zero and one journal.
This analysis cannot establish transfer to unrelated authors.

The [question](QUESTION.md) concerns flags recorded by a bibliographic
index at a single snapshot. It leaves the availability of data elsewhere,
the evidential quality of a paper and the performance of a protein model
unmeasured. No result changed the online policy.
