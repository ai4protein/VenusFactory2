# Transfer to Crossref text-mining link flags

On 143 new journal groups, mean Brier loss under the active procedure
fell from 0.025139 at G1 to 0.018248 at G5. The G5 advantage over
withheld feedback was 0.000836, with a 95% interval by depositing member
of [−0.001327, 0.002639]. An empirical Bayes update achieved a lower
loss of 0.003004. None of the three families met all the criteria for transfer.

[Primary study](../evidence-availability/RESULTS.md) · [Sampling plan](SAMPLE_PLAN.md) · [Transfer criteria](TRANSFER.md) · [Reproduction](../evidence-availability/READBACK.md)

## A highly predictable field

For a journal article in the 2026 sample, the [flag](PROTOCOL.md) records
the presence of a link marked for text mining. It does not establish
permission to use the article or even that the link opens. The fitting
sample contained 296 positive and 272 negative flags and met the minimum
of 32 of each. Neither the authoring questions nor the feedback reports
used Crossref records. We reused the 12 shared first drafts and 36
[writing histories](../evidence-availability/USAGE.md) without further calls.

Across assessment journals, 275 of the first 572 flags and 275 of the
later 572 were positive. That apparent balance conceals near uniformity
within journals. All eight flags were absent in 74 groups and present in
67. Only two groups contained both values. Just 5 of the 572 later flags
differed from the first observation in their journal. This description
was added after reading the [early](observations.json) and
[later](outcomes.json) flags. It did not change any comparison.

The [sample](SAMPLE.md) included 29 depositing members, above the minimum
of 20. The largest contributed 41 of 143 assessment journals. Nine members
also supplied articles for fitting. Of 35,215 hits we retrieved 27,173
records, leaving 8,042 outside the page limits. All 12 windows covering
days 1 to 5 of the month reached the limit. The [screening history](READERS.md)
records an interrupted check of prior overlap and its resolution.

## Five generations on the same articles

The table uses correctly paired reports during writing. The labels refer
to the [original loss definitions](../evidence-availability/COMPARISONS.md).
C and D measure the latest draft before and after four observations.
The reduction A = C − D measures benefit from those observations.
J is the cost of choosing among the same options. E measures terminal
loss when accepting a program also gives it the next review. Lower values
are better for every measure except A.

| Outcome | Mean score | G1 | G2 | G3 | G4 | G5 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Crossref link | Before adjustment | 0.249774 | 0.249185 | 0.250028 | 0.248058 | 0.250637 |
| Crossref link | Conditional forecast | 0.025139 | 0.024269 | 0.023154 | 0.013724 | 0.020104 |
| Crossref link | Benefit from four lookups | 0.224635 | 0.224916 | 0.226874 | 0.234333 | 0.230534 |
| Crossref link | Common options | 0.081142 | 0.081777 | 0.078133 | 0.075183 | 0.079192 |
| Crossref link | Full procedure | 0.025139 | 0.024117 | 0.022221 | 0.018621 | 0.018248 |

J and D both improved from G3 to G4, then deteriorated at G5. The loss
increases from G4 to G5 were 0.004009 [0.001211, 0.007862] for J and
0.006379 [0.004038, 0.008441] for D, using member intervals. E continued
to fall. An earlier version could remain in use even when a new draft
performed poorly on its own.

## Transfer requirements

Each family required every comparison under both resampling schemes
as well as the corresponding family on both Europe PMC tasks. The
numbers are counts of requirements met. The two analyses share all
observations and proposals.

| Outcome | Family | Required | Journal | Member | Both |
| --- | --- | ---: | ---: | ---: | ---: |
| Crossref link | Learning | 19 | 8 | 7 | 7 |
| Crossref link | Choice | 9 | 4 | 4 | 4 |
| Crossref link | Procedure | 9 | 4 | 4 | 4 |

The only difference in pass status between the two uncertainty estimates
concerned the change in A from G3 to G4. Its mean was +0.007459. The
interval was [0.002685, 0.012535] when resampling journals and
[−0.005519, 0.018857] when resampling members. The latter lower limit
fell below the adjacent-generation boundary of −0.002.

Both sets of intervals use 50,000 paired draws of writing blocks and
either journals or whole members. They are pointwise 95% intervals.
The mean weights journals equally in both analyses. A positive
contrast favors paired feedback at G5. The last column counts
positive block means.

| Outcome | Measure | G5 versus | Gain | Journal 95% interval | Member 95% interval | Positive blocks |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Crossref link | A | G1 | +0.005899 | [0.002090, 0.009593] | [0.001235, 0.010567] | 9/12 |
| Crossref link | A | G3 | +0.003659 | [−0.002466, 0.010028] | [−0.006677, 0.014246] | 9/12 |
| Crossref link | A | Displaced | +0.056316 | [0.042007, 0.071119] | [0.036773, 0.078706] | 12/12 |
| Crossref link | A | Withheld | +0.002464 | [−0.000363, 0.005744] | [−0.001665, 0.007622] | 9/12 |
| Crossref link | D | G1 | +0.005035 | [0.001637, 0.008340] | [0.001376, 0.008865] | 9/12 |
| Crossref link | D | G3 | +0.003050 | [−0.001130, 0.007989] | [−0.002041, 0.010121] | 9/12 |
| Crossref link | D | Displaced | +0.056281 | [0.041547, 0.071595] | [0.038782, 0.077383] | 12/12 |
| Crossref link | D | Withheld | +0.001499 | [−0.000753, 0.004000] | [−0.001693, 0.004387] | 8/12 |
| Crossref link | J | G1 | +0.001949 | [−0.000443, 0.004478] | [−0.000287, 0.005618] | 7/12 |
| Crossref link | J | G3 | −0.001059 | [−0.002930, 0.000697] | [−0.003268, 0.000726] | 6/12 |
| Crossref link | J | Displaced | +0.030273 | [0.020973, 0.040679] | [0.014911, 0.052340] | 12/12 |
| Crossref link | J | Withheld | −0.001213 | [−0.002757, 0.000122] | [−0.003402, 0.000356] | 5/12 |
| Crossref link | E | G1 | +0.006891 | [0.004355, 0.009808] | [0.002569, 0.012098] | 12/12 |
| Crossref link | E | G3 | +0.003972 | [0.002718, 0.005458] | [0.001694, 0.006645] | 12/12 |
| Crossref link | E | Displaced | +0.055870 | [0.038997, 0.074502] | [0.029012, 0.091517] | 12/12 |
| Crossref link | E | Withheld | +0.000836 | [−0.000880, 0.002498] | [−0.001327, 0.002639] | 8/12 |

Compared with withheld feedback at G5, all four member intervals
included zero. Compared with displaced feedback, all four excluded
zero in favor of correctly paired feedback. The displaced condition
supplied grades from other journals. A cost of misleading feedback
can therefore coexist with little difference from receiving no report.

## Which procedure used four observations best?

| Outcome | Active | G1 reviewer | Prior losses | Latest draft | Fixed update | Fitted update |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Crossref link | 0.018248 | 0.019259 | 0.015041 | 0.020104 | 0.029773 | 0.003004 |

The [fitted update](../evidence-availability/FORECASTS.md) estimated
the prior size from the fitting journals. Its mean loss was lower than
that of active review in all 12 writing blocks. The gain for active
review relative to this update was −0.015244 [−0.018094, −0.011942]
by member. Against the G1 reviewer on the same offers the gain was
+0.001011 [0.000164, 0.002404], below the planned margin of 0.002.
Selecting by losses on the observed prefix produced a lower mean cost
than active review. The difference favored that selection rule by
0.003207, with a member interval including zero.

## Accepting, keeping and returning

On the common menus, installations could help in 143 journals and hurt
in 132. Returns could help in 31 and hurt in 134. The two directions
can occur in the same journal. Both action types met the original
minimum of 20 journals per direction. Each error requires a loss
difference of at least 0.001 relative to keeping. A false refusal
means missing a beneficial installation while keeping. Keeping can
also miss a beneficial return.

| Outcome | Round | Install / offered | Return / offered | Keep / all | Wrong install | False refusal | Wrong return | Missed return | Mean regret |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Crossref link | G1 | 3603/6864 | 523/4032 | 2738/6864 | 136 | 568 | 418 | 11 | 0.007183 |
| Crossref link | G3 | 3768/6864 | 135/4032 | 2961/6864 | 51 | 339 | 40 | 12 | 0.004174 |
| Crossref link | G5 | 3713/6864 | 190/4032 | 2961/6864 | 78 | 409 | 91 | 12 | 0.005233 |

Compared with G1, G5 made fewer harmful returns but also took many
fewer returns. Compared with G3, wrong installations, false refusals
and harmful returns all increased. The [action table](actions.csv)
also records each step when accepted versions could change later menus.

The next table holds the common menus fixed. Better and worse refer
to any strict cost difference in favor of or against ordinary G5
review. The two interventions removed either the outcome variables
from all credit updates or the credit itself. The earlier observations
remained available.

| Outcome | G5 versus | Choices | Changed | Better | Worse | Equal loss | Mean gain |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Crossref link | G1 | 6864 | 884 | 709 | 167 | 8 | +0.001949 |
| Crossref link | G3 | 6864 | 414 | 135 | 274 | 5 | −0.001059 |
| Crossref link | No outcome fields | 6864 | 1257 | 1246 | 11 | 0 | +0.006369 |
| Crossref link | No credit | 6864 | 1859 | 1846 | 13 | 0 | +0.018323 |

In the active sequence 27 of 155 returns that helped immediately at
steps 1 through 3 increased loss on the final articles. Of 297 that
hurt immediately, 20 reduced terminal loss. See [both time scales](horizons.csv),
[all changes](changes.csv), [all 25,740 costs](cells.csv) and the
[units](MEASURES.md).

## Robustness and interpretation

Omitting one member at a time left the G5 improvement over G1 in E
between 0.004775 and 0.008131. On the 15 journals without a name match
to either fitting or prior development material it was 0.006270. In
the same subset the G5 reduction in J relative to G3 was −0.000420.
These exclusions use strings that can correspond to different people.
The [complete comparisons](comparisons.csv) and [means](means.csv)
preserve the original, unrestricted sample.

The same writing experiment underlies all three tasks. The service,
field, selection period and journals changed together. A reduction in
loss over generations here cannot isolate the contribution of feedback
or establish improvement on other kinds of literature review.
