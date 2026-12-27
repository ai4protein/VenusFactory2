# Why a third revision lost nine correct answers

An authoring agent revised a rule for choosing between two ways to navigate a structured abstract. A shared initial rule answered 176 of 210 papers correctly. With feedback about its own earlier decisions, the agent reached 180 at the second revision, then fell to 171. The final rule was also behind the matched revision control, which scored 174. **This development run did not show sustained improvement.**

## What the agent could change

The task is to find an occurrence of protein or proteins in the Results section of an abstract, or correctly decline if all occurrences are elsewhere. The location label comes from document structure. Two methods look for Results near relative positions 0.65 and 0.75. Their predictions never change. The writer supplies the mathematical function that decides when to change methods. The active method starts as the original, so a switch installs the alternative. Switching back after use is a rollback. Choosing to stay either rejects the proposal or retains an installed alternative.

The [local plan](PLAN.md) used one common initial policy and three rounds of revisions. A desktop Codex process supplied up to twelve signed polynomial terms at each checkpoint. Positive scores switch methods, including when that requires a rollback. Inputs include the most recent and cumulative differences in correct answers and Brier losses, the current installation state, the latest difference in abstentions and the number of observed windows. The numerical interpreter accepts products of three bounded features with constant padding. Arbitrary program text cannot execute. The writer had no article, author or journal identifiers, titles, text or physical method names. It learned from summaries of win, loss, tie and net point counts by decision and prior evidence type. Its previous coefficients were its only persistent state.

We reused a development sample of 115 journals. The aggregate results were already known to the investigators. Writers received feedback about three disjoint groups of 27, 27 and 26 journals. The control paired each decision with the next-window outcomes of another journal at a fixed cyclic offset in that batch. This kept the marginal outcomes by window but disrupted the assignments. Each arm acted from its own previous rule. The remaining 35 journals were omitted from the prompts. They were scored after all seven numerical policies were fixed. This is an internal diagnostic with one authoring lineage. It is not a blinded independent replication.

## Results on the 35 journals omitted from feedback

Each journal has four strictly ordered windows of two reports. W0 is observed. W1 through W3 contribute six reports. Both starting orientations are replayed on the same papers and averaged within journal. Each checkpoint starts from a clean installation state and uses only earlier windows to choose a method. The tie columns score the 128 reports whose preceding window had equal answer counts across methods.

| Generation | Correctly paired feedback | Reassigned feedback | Paired after ties | Reassigned after ties |
|---|---:|---:|---:|---:|
| G0 shared | 176 | 176 | 107 | 107 |
| G1 | 164 | 167 | 102 | 105 |
| G2 | 180 | 173 | 111 | 105 |
| G3 | 171 | 174 | 102 | 111 |

The frozen G0 rule continued to receive each journal's latest observations. On the same papers, choosing by last-window correct count yielded 176 and choosing by lower last-window Brier loss yielded 170, with the active method retained on ties. At the designated G3 endpoint, paired revision lost 2.38 answers per 100 against G0 (0 journals improved, 4 worsened, 31 tied) and 1.43 per 100 against reassigned revision (10 improved, 12 worsened, 13 tied). The G2 peak is not the endpoint.

### What changed from G2 to G3?

In the correctly paired arm only one coefficient changed sign. Let u and c denote the latest and cumulative advantage in correct answers of the other method over the current one. Let p and l be the signs of its latest and cumulative advantages in Brier loss, with lower loss preferred. Let t equal one when u is zero and zero otherwise. The score was

    G2   12c + 6l + 2u - 80pt + t
    G3   12c + 6l + 2u + 80pt + t

When the latest counts are tied and the losses differ, the last term involving p outweighs the rest of the score. G2 picks the higher-loss method, while G3 picks the lower-loss method. A [post hoc replay](mechanism.py) holding the reports fixed localized the decline. Of 105 two-report comparisons in the diagnostic set, 55 had equal prior counts but unequal losses. The selected method changed on all 55 and no others. Across those 55, G3 improved the next answer count in 6, worsened it in 14 and left it unchanged in 35. The aggregate change across the two starting orientations was -18 before halving. Across the 35 journals, 5 gained, 12 lost and 18 tied. The net changes for W1, W2 and W3 were -3, -6 and 0. Generation number and within-journal window are different indices.

Replaying these same two rules on the three successive feedback batches gives G3 minus G2 differences of -4, -4 and +9. On the diagnostic journals the difference was -9. The last batch favored the sign change and the earlier two opposed it. This is consistent with sensitivity to recent feedback. It does not identify the writer's internal reason for changing the coefficient. The two methods are heuristics. Higher loss is not a general recommendation.

### Decisions and common rollback opportunities

Each cell gives counts of beneficial, harmful and tied decisions against the alternative at the next window. Counts retain both starting orientations, so they are not independent observations. Every row has 210 oriented decisions on the same 210 papers, each decision governing two papers.

| Rule | Install | Reject | Roll back | Retain |
|---|---:|---:|---:|---:|
| G0 | 11 / 10 / 31 | 19 / 12 / 57 | 5 / 4 / 8 | 13 / 6 / 34 |
| Paired G2 | 18 / 8 / 36 | 19 / 7 / 52 | 9 / 5 / 13 | 10 / 4 / 29 |
| Paired G3 | 13 / 14 / 38 | 13 / 12 / 50 | 7 / 8 / 15 | 7 / 6 / 27 |
| Reassigned G3 | 15 / 12 / 37 | 13 / 12 / 50 | 9 / 6 / 14 | 8 / 6 / 28 |

Different paths create different rollback opportunities. Forcing installation for W1, observing W1 and choosing for W2 standardized the opportunity. Across 70 oriented cases, the paired G2 rule reversed 35 times (10 beneficial, 4 harmful, 21 tied). G3 reversed 35 times (5 beneficial, 9 harmful, 21 tied). The number of reversals alone would miss this change. [Full action and conditional accuracy tables](scores.json) include both baselines and every revision.

## Budget and reproducibility

We requested gpt-6.3-astra with ultra reasoning through desktop Codex. All seven calls returned valid mathematical expressions without a terminal error. The event stream recorded 28 reconnections. The model and effort actually delivered were not independently exposed. Dollar cost was unavailable. Both revision arms had one request per round, an identical 720 second limit, equal observed input token counts per round and the same response format and size check. Outputs differed. The two arms had equal revision opportunities, not equal realized token expenditure.

| Requests | Input | Output | Total |
|---|---:|---:|---:|
| Shared G0 | 14,473 | 1,230 | 15,703 |
| Three paired revisions | 44,737 | 8,712 | 53,449 |
| Three reassigned revisions | 44,737 | 3,764 | 48,501 |
| All seven | 103,947 | 13,706 | 117,653 |

Reasoning tokens (12,850) are a subset of output tokens. No cached input was reported. [Per-call counters](resource_counts.json) and [numerical rules](coefficients.json) contain no private receipts. Each coefficient row stores the integer coefficient and three zero-based indices into the feature order in [the interpreter](selector.py). The score replay checks the numerical decisions, not regeneration by a remote model. A repeated generation is not assumed deterministic.

Use Python 3.12 or newer from this directory. The scripts read the local or adjacent pinned window summaries. They use no network or agent services.

```sh
python -B -E -S -W error -m unittest discover
python -B -E -S -W error verify.py
python -B -E -S -W error mechanism.py
```

Two implementations agree on all nine rules. The first packaging attempt omitted a counter import required by the standalone scoring module. The import was restored and the offline output checked against the original score digest. An early synthetic test overcounted a hand-built baseline by one answer per journal. The expectation was corrected before scoring, without changing how answers were counted. The acquisition and evaluation failures of the source study remain separate from model response failures.
