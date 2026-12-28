# Does choosing what to read improve later decisions?

Each linked checkpoint from G1 to G4 found more relevant papers than G0
**during feedback collection**. Performance changed little on subsequent
test articles. The initial program found 1.3555 relevant
papers per two test reads and the final one found 1.3571. The paired gain
was 0.0016 (95% interval -0.0081 to 0.0111). Most of the apparent decline
in decision regret accompanied a decline in the value of the alternatives.
No primary claim passed the [study criteria](PROTOCOL.md).

## What changed across generations?

The task is document screening. We used the presence of an article in
the [DrugProt training index](https://doi.org/10.5281/zenodo.4955411) for
development and the [BioCreative VI document judgments](https://aclanthology.org/W17-2321/)
for transfer. No individual entities, effects or interactions were scored.
Development used four chronological windows from a previously studied
[panel](../reading-edits/README.md). The external task changed both
collection and labeling criterion. Earlier work had accessed the NCBI
archive for other purposes. This is one transfer of frozen procedures,
with no guarantee that the corpus was unseen in earlier work or pretraining.

The writer could rewrite three expressions determining which two of eight
articles to read, how to edit a ranking and when to retain, adopt or
restore a ranking. Valid program revisions entered the next wave. The
program itself did not decide whether to install its own replacement.
The decisions evaluated here concern the ranking weights.

All arms began at G0. The linked writer received summaries derived from
correctly paired labels. The shuffled writer received summaries after
randomly swapping the two labels within selected pairs. This preserves the
number of hits in the pair but can change the proposed ranking and later
sampling. The blind writer saw its parent program alone. Its running
program still read labels. All checkpoints ran on correct pairings in
the external comparison.

### External yield by generation

| Checkpoint | Linked | Shuffled | Blind | Linked change from previous (95% interval) |
|---|---:|---:|---:|---:|
| G0 | 1.3555 | 1.3555 | 1.3555 | |
| G1 | 1.3574 | 1.3584 | 1.3604 | +0.0020 (-0.0062, 0.0094) |
| G2 | 1.3564 | 1.3594 | 1.3594 | -0.0010 (-0.0033, 0.0013) |
| G3 | 1.3581 | 1.3590 | 1.3590 | +0.0016 (-0.0016, 0.0059) |
| G4 | 1.3571 | 1.3594 | 1.3584 | -0.0010 (-0.0026, 0.0007) |

The [transfer panel](flow.json) comprises a common fit on 1,024 training
articles, 2,560 separate training articles for feedback and 1,024 test
articles. The training partition lost two incomplete records. No test
records failed screening. Of the eligible records, 496 training and 403
test articles remained outside these blocks. The [source archive](https://github.com/ncbi-nlp/BC6PM)
and two members are identified by digest. The primary endpoint is hits
per two test reads after 20 support reads. Within each of 32 disjoint
artificial episodes, we averaged eight sampling replicates and three
program lines. All intervals use 20,000 paired resamples of these episodes,
conditional on the fit, grouping, corpus and realized programs. They are
marginal intervals. Neither replicates nor lines increase the episode count.

G4 improved in seven episodes, declined in four and tied in 21 against G0.
Its paired effects across the three lines were -0.0010, +0.0039 and +0.0020.
Leaving out one episode at a time gave -0.0007 to +0.0044. G4 trailed
the shuffled writer by 0.0023 (-0.0075 to 0.0023 for linked minus shuffled)
and the blind writer by 0.0013 (-0.0055 to 0.0020). Running each program
for both stages from the original start gave a G4 gain over G0 of 0.0003
(-0.0081 to 0.0091).

| Fixed comparator | Yield | G4 minus comparator (95% interval) |
|---|---:|---:|
| Title words | 1.1953 | +0.1618 (0.0684, 0.2526) |
| Abstract words | 1.2578 | +0.0993 (0.0169, 0.1846) |
| Title character triples | 1.1875 | +0.1696 (0.1006, 0.2396) |
| Abstract word pairs | 1.2578 | +0.0993 (-0.0023, 0.2035) |
| Structural features of the text | 1.0859 | +0.2712 (0.1816, 0.3613) |
| Joint linear ranking | 1.3594 | -0.0023 (-0.0104, 0.0052) |
| Equal weights | 1.2813 | +0.0758 (0.0052, 0.1491) |
| Supervised combination from G0 readings | 1.2920 | +0.0651 (0.0007, 0.1315) |
| Inherited ranking after stage one | 1.3574 | -0.0003 (-0.0075, 0.0059) |

The six columns share a [training fit](../reading-edits/projection.py).
The supervised combination uses the same six second-stage pools sampled
by G0. Holding and keeping the incumbent coincide. In the two-stage
design, restoring the predecessor whenever available and otherwise
holding also gives the joint linear ranking. These repeated contrasts
do not constitute independent support.

## Acquisition and use of information

For each test episode, we crossed the program that acquired the history
with the program that used it. All log replays reused the actual
inclusion probabilities. Changing the history alone improved terminal
yield by 0.0033 (-0.0026 to 0.0091). Applying the new updater to the
original history gave 0.0000 (-0.0078 to 0.0075). Their interaction
was -0.0016 (-0.0085 to 0.0055). Keeping the two labels in their original
order instead of randomizing their order gave the G4 updater a difference
of -0.0042 (-0.0091 to 0.0000).

G4 changed the sampling distribution relative to the original sampler
in 2,758 of 4,608 second-stage draws. Among equal distributions there
were no changed draws. Keeping the G4 editor and gate but replacing its
sampler gave 1.3561 hits with the initial sampler and 1.3597 with uniform
sampling. Neither comparison favored the G4 sampler conclusively.

Support yield increased from 0.8555 to 0.8852, a gain of 0.0297
(0.0145 to 0.0447). Combining support and test reads gave a gain of
0.0217 (0.0097 to 0.0330). Of 233 additional hits summed over repeated
paths, 228 came from support reads and five from test reads.
In [post hoc comparisons](followup.py) the combined gain over the
shuffled arm was 0.0009 (-0.0070 to 0.0086) and over the blind arm
0.0081 (-0.0010 to 0.0168). The support gain over G0 alone cannot
establish that aligned feedback improved later decisions.

### When did performance change?

The terminal result does not reproduce a general decline at G3. The
three lines gained -2, 0 and +7 hits relative to G2 over the repeated
paths. Removing one episode eliminated the net increase. In a diagnostic
that evaluated all eight combinations of old and new components, replacing
the sampler, editor and gate contributed +0.00109, +0.00011 and +0.00043
hits per two reads respectively, each with an interval spanning zero.
On identical G0 histories, the G3 updater lost 0.00065 relative to G2
(-0.00195 to 0.00065).

G4 changed 713 of 768 proposals from G3. Only 41 decisions and 14 final
hit totals changed. A post hoc comparison of G4 and G3 found a combined
decline of 0.0084 (-0.0146 to -0.0023 for G4 minus G3), with 87 of
90 lost hits in support reading. The three lines lost 2, 61 and 24 support
hits. This comparison is exploratory and uses the same episodes.

## Acceptance, rejection and rollback

A gate can appear more accurate when fewer alternatives improve on
holding. We therefore report two comparisons. In the first, each program
creates its own alternatives. In the second, all gates face exactly
the G0 proposals, inherited state and sampled observations.

| Path | Adopt / hold / revert | Harmful adoptions | Missed better actions on holds | Harmful returns | Regret | Best gain available above holding |
|---|---:|---:|---:|---:|---:|---:|
| G0 | 99 / 633 / 36 | 24 | 72 | 6 | 0.03516 | 0.03320 |
| G4 own proposals | 30 / 731 / 7 | 7 | 40 | 0 | 0.01693 | 0.01660 |
| G4 gate on G0 proposals | 53 / 706 / 9 | 17 | 84 | 0 | 0.03483 | 0.03320 |

Counts cover 768 decisions per row, including the same G0 decision
repeated across lines. Costs use hits per two reads. Relative to G0,
regret fell by 56 hits summed over all paths, while the best available
gain fell by 51. The difference accounts for the five additional hits.
With the proposals fixed, regret fell by one hit and losses from missed
switches **increased** by 12, or 0.0039 per two reads (0.0003 to 0.0085).
Holding the alternatives fixed also makes the reduction in regret exactly
equal to the improvement in yield.

G4 had 81 opportunities across ten episodes to restore an earlier ranking.
Its seven returns
on its own histories all improved on holding but came from only two
episodes. Its advantage over disabling return was 0.0023 (0.0000 to
0.0065). With G0 proposals it returned nine times, again benefiting
in only two episodes. It failed the requirements for superiority over
the forced actions and for reducing all three costs.

### What could the writer learn about mistakes?

The [development audit](exposure_audit.py) reconstructs 288 stream
summaries and 36 request digests. During wave g the writer receives
the current G(g-1) estimates and, from wave two onward, estimates about
the preceding G(g-2) decision. These are delayed, noisy comparisons.
The blind writer receives no stream summaries.

Among 96 linked summaries, nine followed adoptions and 63 followed holds.
The other 24 had no preceding decision. Only two alarms followed
adoptions and four followed holds. Four of the 12 linked requests
contained any positive delayed signal. Clearing the preceding event
in replay changed available scores in four records and changed no
proposal or action. This holds the submitted program fixed. It does
not tell us what the writer would have produced without those numbers.
All three arms first returned to a predecessor in the final wave.
No subsequent development wave could expose a rollback error.

### Can a later decision use an error signal?

The primary evaluation has two stages. A third is needed to study
the response to a return made in stage two. A separate diagnostic
uses the same support budget in three stages. It compares the final
decision with and without the previous event. It assesses the preceding
decision against one counterfactual on the two new proposal pools.
For a hold this is the declined proposal, whereas terminal regret
allows the best of all available actions.

| Checkpoint | Returns in stage two | Signals after a return | Final actions changed | Net terminal hits with last event |
|---|---:|---:|---:|---:|
| G0 | 18 | 3 | 0 | 0 |
| G1 | 1 | 0 | 2 | -1 |
| G2 | 1 | 0 | 4 | -2 |
| G3 | 3 | 0 | 7 | -4 |
| G4 | 0 | 0 | 0 | 0 |

At G3, two of the four lost hits followed a decision that was inferior
on the two subsequent proposal pools. The remaining two followed
other decisions. The aggregate difference per two reads was -0.0013
(-0.0036 to 0.0000). At G4, 22 paths could have reverted in stage
two and none did. Retaining the previous event changed 36 proposals
and two retained weight vectors but no final action or test list.
This design yielded no evidence of useful learning after an erroneous
return.

At G4 the alternatives differed on 155 paths. There were 54 alarms,
36 harmful preceding decisions on the full proposal pools and 23 cases
in both groups. Only four alarms were certain given the labels read.
The sharp bounds left 110 comparisons unresolved. In only one comparison
did the per-pool cap preclude simultaneous observation of all differing
positions. Eleven of the 155 actually achieved complete coverage.
The [identification calculation](IDENTIFICATION.md) thus describes a
real but uncommon hard limit here. Sparse observations and similarity
of the alternatives were more common.

## Delivery and reproducibility

The local Codex client requested gpt-6.3-astra with ultra effort, no
tools, one call and up to 720 seconds per slot. The returned telemetry
confirmed neither the served model nor the effort level and gave no
monetary costs. All 36 slots reported tokens. Equal opportunities and
timeouts did not imply equal token use.

| Writer | Valid / requested | Tokens |
|---|---:|---:|
| Linked | 12 / 12 | 255,732 |
| Shuffled | 11 / 12 | 261,233 |
| Blind | 10 / 12 | 267,755 |
| Total | 33 / 36 | 784,720 |

Input accounted for 573,257 tokens and output for 211,463. Cached input
(28,114) and reasoning output (197,852) are subsets. The client reported
145 reconnections. Three invalid expressions consumed 62,480 tokens.
The affected slots were G1 shuffled line 2 and G3 blind lines 1 and 2
(zero-based lines). They retained their parents. No extra requests
replaced failures. The incomplete delivery also rules out the joint
claim under the protocol.

The [protocol](PROTOCOL.md), [scoring details](SCORING.md), [preflight](PREFLIGHT.md)
and [integration observations](INTEGRATION.md) accompany the executable
record. The [program lock](programs.lock) binds submissions, selected
histories, status and attempts. The [transfer lock](transfer.lock)
binds the anonymous projection and acquisition record. The
[score lock](score.lock) binds all four outcome files and [449 estimates](results.json)
with paired intervals, line means and leave-one-episode-out ranges.
The development ablation and additional paired contrasts are post hoc
and do not affect the locked tests.

From this directory with Python 3.12 or later, the following commands
require no services or model credentials. Keep the paths listed in
[bundle.txt](bundle.txt) relative to the repository root.

```text
python -B -E -S -W error -m unittest discover
python -B -E -S -W error evaluate.py
python -B -E -S -W error exposure_audit.py
python -B -E -S -W error followup.py
```

The full replay should end with
`2d6688c457b81e59d051e7247442a73d52efc020dd614c0c6c192b73af0e9a4f`.
The evaluation verifies the numerical development path without reissuing
any request. It checks the source and data commitments and reproduces
the decisions and statistics. It does not reproduce the original model
generation or independently corroborate private delivery contents.

For a new offline session, run
`python -B -m agent.scientist.evidence_lab.active_cli --help` from
the repository's src directory. The [command](../../../src/agent/scientist/evidence_lab/active_cli.py)
requests two labels at a time. Supply stable anonymous local integers
and pass the full returned state to continue. The interface stores no
persistent registry and makes no change to online defaults.
