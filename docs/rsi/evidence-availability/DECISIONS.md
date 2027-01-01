# What changed when G5 reviewed the same alternatives as G1?

On full text, G5 made 479 choices with lower realized loss and 313
with higher loss than G1. The mean loss nevertheless increased. On
average the improvements saved 0.069137 per improved decision and the
setbacks cost 0.116812 per worsened decision. The sizes of the errors
explain how a majority of better choices can accompany higher loss.

The [main results](RESULTS.md) compare the five generations and all
feedback conditions. Here we follow the paired programs. We distinguish
the same four menus for every reviewer from the sequence in which each
decision can change the available versions. The [feedback analysis](CREDIT.md)
asks how much a prior mistake directly affects the next choice.

## Choices at the same opportunities

The [common menus](FORECASTS.md) always contain the option to keep.
Earlier observations determine which changes are available. A reviewer
can advise without changing the menu at the next step. We counted
distinct journals where an alternative had at least 0.001 lower or
higher Brier loss than keeping. A journal can contribute to both
columns at different steps. Both alternatives exceeded the minimum
of 20 journals in each direction.

| Outcome | Alternative | Helped in | Harmed in | All journals | Both ≥ 20 |
| --- | --- | ---: | ---: | ---: | ---: |
| Supplements | Installation | 80 | 78 | 82 | Yes |
| Supplements | Return | 43 | 64 | 82 | Yes |
| Full text | Installation | 131 | 119 | 133 | Yes |
| Full text | Return | 52 | 115 | 133 | Yes |

A wrong installation or return increased loss by at least 0.001 relative
to keeping. A false refusal or missed return arose when the reviewer kept
the current version and that change would have reduced loss by at least
0.001. Both missed opportunities can occur together. Regret averages the
excess over the lowest realized cost, including smaller differences.

| Outcome | Round | Install / offered | Return / offered | Keep / all | Wrong install | False refusal | Wrong return | Missed return | Mean regret |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Supplements | G1 | 2178/3936 | 245/1968 | 1513/3936 | 599 | 410 | 107 | 244 | 0.036106 |
| Supplements | G3 | 2209/3936 | 197/1968 | 1530/3936 | 602 | 398 | 70 | 253 | 0.036308 |
| Supplements | G5 | 2219/3936 | 267/1968 | 1450/3936 | 616 | 389 | 142 | 237 | 0.036527 |
| Full text | G1 | 3465/6384 | 462/3528 | 2457/6384 | 483 | 766 | 331 | 195 | 0.028330 |
| Full text | G3 | 3457/6384 | 257/3528 | 2670/6384 | 441 | 760 | 164 | 212 | 0.028730 |
| Full text | G5 | 3443/6384 | 255/3528 | 2686/6384 | 465 | 792 | 155 | 203 | 0.028870 |

On full text, wrong returns fell from 331 to 155, but the reviewer also
chose fewer returns (462 to 255), missed more beneficial returns (195 to 203)
and declined more beneficial installations (766 to 792). On supplements,
G5 had 142 wrong returns compared with 107 at G1. Each generation faced
the same number of opportunities for each type of change.

## Why the G5 comparison could not reach its margin

The [bound computed before scoring](ATTAINABLE.md) used the fact that
the first three decisions were graded by the next support flag. Their
contributions were already fixed. The fourth decision was the only one
graded on the four later articles. All programs for a journal had to
share its outcomes.

Each entry below is a contribution to the G5 reduction in mean decision
loss J relative to G1. Each step already includes its weight of one quarter.
This breakdown uses the [supplement](changes_supplements.csv) and
[full-text](changes_text.csv) decisions and the [limits](attainable.csv).

| Flag | Step 1 | Step 2 | Step 3 | First three | Step 4 | Highest possible step 4 | Highest total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Supplements | −0.000005 | −0.000192 | −0.000093 | −0.000290 | −0.000131 | +0.000963 | +0.000673 |
| Full text | −0.002116 | +0.000876 | +0.000259 | −0.000982 | +0.000442 | +0.002117 | +0.001135 |

For full text the first step alone cost 0.002116. At the first choice no
feedback from a previous decision in that journal existed. The next two
steps offset part of that loss. Even the most favorable final flags could
have contributed only 0.002117 to J. For supplements the largest possible
final contribution was below 0.001.

The six rows below were the only requirements ruled out before scoring.
The [criteria](COMPARISONS.md) require a gain of at least 0.002 for G5
against G1 and the two controls. The slope and adjacent changes have no
separate point margin. The lower interval endpoint must exceed zero,
except for adjacent changes where it must exceed −0.002. A ceiling
bounds the lower endpoint from above. A value above the threshold leaves
that requirement unresolved. Different comparisons can attain their
maxima at different outcomes.

| Flag | Paired comparison | Largest gain | Ceiling on lower limit | Margin ruled out | Lower limit ruled out |
| --- | --- | ---: | ---: | ---: | ---: |
| Supplements | G5 versus G1 | 0.0006725 | 0.0001274 | Yes | No |
| Supplements | G5 versus withheld | 0.0009811 | 0.0003019 | Yes | No |
| Full text | G5 versus G1 | 0.0011353 | −0.0022205 | Yes | Yes |
| Full text | G5 versus withheld | 0.0032790 | −0.0009267 | No | Yes |
| Full text | Five-round slope | 0.0007234 | −0.0000222 | — | Yes |
| Full text | G2 versus G1 | 0.0000716 | −0.0030181 | — | Yes |

These bounds apply to the particular forecasts on these journals. They
make no prediction about a different set of programs or observations.
The [complete table](attainable.csv) includes all 74 limits, each checked
against the [observed comparisons](comparisons.csv).

## Credit and the next choice

For each comparison the last column gives the reduction in J with
ordinary G5 review. A change with equal loss can occur when the action
changes and the resulting probabilities coincide. The two interventions
either removed the four outcome variables from every credit update or
set both credits to zero. The earlier support flags remained visible.

| Outcome | G5 versus | Choices | Changed | Better | Worse | Equal loss | Mean gain |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Supplements | G1 | 3936 | 363 | 158 | 205 | 0 | −0.000421 |
| Supplements | G3 | 3936 | 306 | 112 | 194 | 0 | −0.000219 |
| Supplements | No outcome fields | 3936 | 485 | 339 | 146 | 0 | +0.000036 |
| Supplements | No credit | 3936 | 897 | 658 | 239 | 0 | +0.002049 |
| Full text | G1 | 6384 | 793 | 479 | 313 | 1 | −0.000540 |
| Full text | G3 | 6384 | 585 | 269 | 314 | 2 | −0.000140 |
| Full text | No outcome fields | 6384 | 658 | 538 | 120 | 0 | +0.002831 |
| Full text | No credit | 6384 | 1656 | 1417 | 239 | 0 | +0.012057 |

On full text the ordinary reviewer improved on zero credit by 0.012057
and on credit without the four outcome fields by 0.002831. On supplements
those gains were 0.002049 and 0.000036. These are differences between
versions of the same reviewer at G5. They do not measure growth from G1.

## When the reviewer can change its own successor

In the active sequence, fewer proposed versions are available at G3 than
at G5. Offers and previous decisions also determine how often the reviewer
can return. Counts across checkpoints have different denominators.

| Outcome | Round | Install / offered | Return / offered | Keep / all | Wrong install | False refusal | Wrong return | Missed return | Mean regret |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Supplements | G3 | 551/1968 | 396/799 | 2989/3936 | 180 | 527 | 221 | 129 | 0.009079 |
| Supplements | G5 | 1105/3936 | 382/997 | 2449/3936 | 434 | 1010 | 195 | 144 | 0.011860 |
| Full text | G3 | 1274/3192 | 679/2194 | 4431/6384 | 358 | 696 | 341 | 268 | 0.006360 |
| Full text | G5 | 2122/6384 | 527/2453 | 3735/6384 | 528 | 1655 | 301 | 255 | 0.009005 |

At G5, we also [forced each alternative](HORIZON.md) in turn and let the
resulting program finish the sequence. The table compares that path with
forcing the reviewer to keep at the same step. Available includes all
possible changes. Enacted restricts to changes the procedure made. Changes with
an absolute gain below 0.001 count toward the total only. At the last step immediate and terminal gains coincide,
so the table uses steps 1 to 3.

| Outcome | Option | Scope | Steps 1–3 | Helped next | Then harmed | Harmed next | Then helped |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Supplements | install | available | 2952 | 1342 | 258 | 1449 | 216 |
| Supplements | install | enacted | 791 | 481 | 85 | 279 | 59 |
| Supplements | return | available | 619 | 237 | 47 | 345 | 86 |
| Supplements | return | enacted | 275 | 105 | 13 | 160 | 36 |
| Full text | install | available | 4788 | 2766 | 367 | 1874 | 394 |
| Full text | install | enacted | 1818 | 1343 | 154 | 415 | 104 |
| Full text | return | available | 1602 | 504 | 136 | 1049 | 102 |
| Full text | return | enacted | 427 | 165 | 35 | 258 | 35 |

For example, 35 of 165 enacted returns on full text that helped on the
next article worsened the terminal predictions. Another 35 of 258 returns
that hurt initially improved the terminal predictions. Summing gains over
steps would reuse the same later articles. See the [first examples](EXAMPLES.md)
and the complete [supplement](horizons_supplements.csv) and
[full-text](horizons_text.csv) counts.
