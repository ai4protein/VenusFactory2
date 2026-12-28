# When the approval rule stops reverting

The fourth-generation rule improved mean relevance forecasts over the
starting rules on BioCreative III ACT. The sole lineage with a valid initial
submission deteriorated on both benchmarks when compared with its start.
A fixed policy that always accepted the proposed classifier outperformed
G4 on both. From G2 onwards
the paired writers never reverted with complete history, even though the
previous classifier would have won 11 ACT and nine IAS comparisons. The
experiment fails the criteria for sustained improvement and for learning
when to reverse a change.

## What changed

Scientist revised two arithmetic expressions for approving or undoing
updates to a literature screen. Each episode offered the same three
classifiers, trained on older IAS examples, pooled IAS and ACT examples,
or ACT examples alone. Holding kept the pooled version. Adoption selected
the ACT version and reversion restored the IAS version. The history of
versions was constructed for this comparison. Switching did not retrain a
classifier or modify any production service.

Four articles with known judgments supplied the screen. Eight separate
articles measured all three outcomes, including declined options. The
labels concern relevance for protein interaction curation, with no
assessment of individual interactions. The [sampling design](DESIGN.md)
describes the [ACT](https://doi.org/10.1186/1471-2105-12-S8-S3) and
[IAS](https://doi.org/10.1186/gb-2008-9-s2-s4) collections, the
[archived copy](https://github.com/dqshuai/text_classification-of-biomedicine/tree/c2aee2fba42ad8b7e5fc491570cfd7bbc9dc1e9c)
and the article exclusions. A second implementation rebuilt the labels,
partitions and forecasts from the pinned sources.

The [development panel](screen.json) supplied 72 decisions from 24 journals.
Four successive releases of 18 decisions each went to three writer lines.
Each line started three branches at G0. At each revision the writer saw
its parent and either aligned outcomes, whole audit triples shuffled among
screens within a release, or no examples. The first two arms also saw the
parent's decisions on the examples. A valid revision replaced the previous
program directly. The five generations and their histories were committed
in `7357c3d6` before scoring the final eight articles of each held episode.

The primary comparison gave every program the same 72 completed development
examples, including G0 and programs written without examples. This isolates
differences between rules from differences in the amount of memory.
The [analysis plan](SPEC.md) also specifies empty memory, just the first
wave and the history originally available to each branch. No held audit
updated any rule. The new measurements refer to these approval episodes.
We cannot exclude article exposure in previous research or model training.

## Held performance

ACT contributed 140 episodes from 69 journals outside the development
panel, with 560 screening and 1,120 audit articles. IAS contributed 56
disjoint blocks, with 224 screening and 448 audit articles. There were 180
and 228 positive audit labels respectively. Each three-writer comparison
uses the same articles. Mean losses below are Brier scores per article
multiplied by 1,000. Lower is better.

| Collection | Writer feedback | G0 | G1 | G2 | G3 | G4 |
|---|---|---:|---:|---:|---:|---:|
| ACT | Paired | 124.888 | 118.470 | 117.577 | 115.986 | 117.425 |
| ACT | Permuted | 124.888 | 118.674 | 114.360 | 114.075 | 117.218 |
| ACT | Unaided | 124.888 | 114.760 | 114.808 | 114.832 | 115.094 |
| IAS | Paired | 181.088 | 175.589 | 177.888 | 180.433 | 184.258 |
| IAS | Permuted | 181.088 | 178.144 | 176.785 | 178.441 | 178.820 |
| IAS | Unaided | 181.088 | 175.627 | 176.962 | 177.434 | 178.211 |

Positive gains favor the paired program. Intervals are marginal 95%
percentile intervals from 20,000 paired resamples of whole ACT journals
or IAS blocks. Within each journal all episodes receive equal weight.
Journal weights are equal regardless of size. IAS journal identities were
masked, so the IAS intervals describe variation across blocks and cannot
account for shared journals. All intervals condition on the fitted
classifiers, development waves and writers.

| Contrast | ACT | IAS |
|---|---:|---:|
| G4 vs G0 | +7.463 [1.107, 14.776] | -3.170 [-11.448, 5.322] |
| G3 vs G2 | +1.591 [0.007, 3.185] | -2.545 [-6.436, 0.758] |
| G4 vs G3 | -1.439 [-3.996, 0.866] | -3.825 [-8.807, 0.408] |
| G4 vs permuted writer | -0.207 [-3.963, 3.362] | -5.438 [-11.786, 0.810] |
| G4 vs unaided writer | -2.331 [-5.597, 0.776] | -6.048 [-12.158, -0.003] |
| G4 vs always adopt | -4.847 [-8.148, -1.846] | -7.751 [-13.964, -1.785] |
| G4 full vs empty history | +11.855 [3.168, 22.059] | -2.985 [-13.487, 7.964] |
| G4 full vs first wave only | -2.049 [-3.989, -0.293] | -5.841 [-10.244, -2.323] |
| G4 full vs shuffled memory | +0.018 [-0.424, 0.408] | -0.657 [-1.810, 0.178] |
| Change in pairing advantage since G0 | +0.001 [-0.536, 0.510] | +0.078 [-0.611, 0.831] |
| G4 vs removing explicit error terms | -0.316 [-4.341, 3.889] | -8.245 [-15.086, -1.614] |
| Change in relevant papers per two reads | +0.007 [-0.026, 0.039] | +0.054 [-0.012, 0.125] |

Every paired program with empty memory chose the screen winner in every
episode. The change in the benefit of full memory therefore equals the
warm G4 gain over G0 exactly. These two contrasts supply the same evidence.
The global, winner-specific and smoothed historical mean rules also agreed
with always adopting on every episode.
The [complete results](results.json) include all baselines, contrasts,
line-specific gains, group deletion ranges and secondary reading yield.

## Which decisions changed?

In the paired arm, every G2 to G3 change under fixed memory replaced
holding with adoption.
In ACT 31 improved and 14 deteriorated. In IAS 11 improved and 23
deteriorated. From G3 to G4 both groups lost ground on average. Switching
from adoption back to holding contributed -3.049 on ACT and -4.922 on IAS,
partly offset by switches in the other direction (+1.610 and +1.096).
These are contributions to the full mean.

| Collection | Generation | Choices | Held despite a better option | Harmful adoptions | Harmful reversions | All reversions |
|---|---|---:|---:|---:|---:|---:|
| ACT | G0 | 420 | 84 | 88 | 33 | 39 |
| ACT | G4 | 420 | 64 | 112 | 0 | 0 |
| IAS | G0 | 168 | 31 | 36 | 22 | 28 |
| IAS | G4 | 168 | 46 | 57 | 0 | 0 |

These are raw writer decisions. Harm is relative to holding. The
[secondary accounting](SECONDARY.md) separates outright refusals from
switching to a suboptimal alternative. The primary missed-action counts
also include switches that missed a better option and can overlap.
The disappearance of harmful reversions coincided with a complete loss
of reversion on these screens. Reading yield provides no clear evidence
of a benefit at two reading positions.

## What the memory could encode

With a fixed bank the historical inputs take only three sets of values
indexed by the original screen winner. Current losses still vary inside
each set. A [compiled memory](../../../src/agent/scientist/evidence_lab/curation_memory.py)
reproduced all 6,300 ACT and 2,520 IAS warm decisions across the nine
paths. Within-wave, within-winner shuffles moved 59 of 72 audit triples
without changing any historical summary. The unrestricted within-wave
permutations can test the value of associations between strata. The
summary cannot preserve pairings within a stratum. The error inputs
describe mistakes of the original screen winner. Parent-specific choices
are supplied to the writer separately.

A [channel check](INTERPRETATION.md) addresses an indirect effect of a
removed action on the other action's missed gain. On ACT the advantage
of G4 over suppressing the six reversion fields was +3.978. Removing the
indirect path as well gave +5.224. On IAS the corresponding contrasts
were -1.316 and -1.637. These are sensitivities of the final rules.
They cannot remove the effect of earlier exposure during revision.
[Diagnostics](diagnostics.json) also separate program and memory changes
under the growing bank.

### Post hoc limits of a winner-only rule

After scoring, we enumerated the [27 mappings](bounds.json) from the
three possible screen winners to the three actions. Always adopting
minimized empirical loss in development and ACT, even when the mapping
could be selected with knowledge of the audit. In IAS, holding whenever
the predecessor won and adopting otherwise would have gained 2.446 over
always adopting. No such mapping was used to revise the programs. This
bound concerns rules that see only the screen winner. The submitted rules
also see the numerical screen costs. The result illustrates why observing
multiple kinds of error need not make them predictable from the historical
summary.

## Deliveries and reproducibility

The local Codex CLI requested `gpt-6.3-astra` at `ultra` effort, one
attempt with a 720-second limit per slot. Service telemetry supplied neither
independent confirmation of the actual model and effort nor monetary cost.
The budget matched opportunities and time limits. Realized usage varied.

| Requests | Valid / total | Input tokens | Output tokens | Total tokens |
|---|---:|---:|---:|---:|
| Shared starts | 1 / 3 | 43,461 | 8,315 | 51,776 |
| Paired | 12 / 12 | 181,344 | 117,425 | 298,769 |
| Permuted | 11 / 12 | 181,206 | 103,462 | 284,668 |
| Unaided | 11 / 12 | 176,524 | 46,491 | 223,015 |
| All | 35 / 39 | 582,535 | 275,693 | 858,228 |

The [request ledger](requests.jsonl) includes 156 reconnections and all
four invalid submissions. Two shared starts (17,005 and 17,482 tokens)
used the raw screen fallback. In the third line, the permuted G1 and
unaided G3 slots (21,968 and 18,533 tokens) retained their parents. No
replacement was requested. The ACT G4 gains over G0 were -2.821, +8.510
and +16.701 by line. The positive average depends on improvements over
fallback starts. Each control arm had one invalid revision and retained
its parent. The programs therefore fail the complete-delivery requirement, independently
of their numerical results.

Use Python 3.12 or later with LF line endings. The [preflight record](PREFLIGHT.md)
describes an initial checkout failure. From this directory run the following
commands with no network or model access.

```sh
python -B -E -S -W error -m unittest discover
python -B -E -S -W error replay.py
python -B -E -S -W error bounds.py
```

The replay checks the [program lock](programs.lock), reconstructs prompt
digests, usage and parent paths, recomputes actions using two interpreters
and verifies the [numerical outputs](replay.lock). The last command checks
the separate post hoc enumeration. To independently regenerate the article
projections, use a new directory and public network access.

```sh
python -B -E -S -W error replay.py --sources 596a54544a3f1eee952199a02a0d5a3566116bbc7d637ff6f1e4c99900d0a5de new-projection
```

Compare the new held file digest with [test.lock](test.lock). The
[manifest](bundle.txt) lists the paths for a portable Git archive.
These checks can reproduce the numerical comparison from public inputs.
They cannot reproduce the original language model responses.
