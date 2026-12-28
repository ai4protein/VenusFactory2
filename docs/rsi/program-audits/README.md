# When an approval decision cannot repair the candidate set

In 121 of 132 literature screening tasks, keeping the active program,
installing its proposed replacement and restoring its predecessor yielded
the same number of marked articles. Even when delayed feedback changed
the observed hit counts, the preferred action rarely changed. The
[predefined information screen](design.md) passed **2 of 13** conditions.
This development sample does not support a new same-menu author experiment.

## What transferred

The [earlier study](../revision-calibration/README.md) used eligibility
judgments. Here the question was which two of eight articles to prioritize
for a check of bibliographic links. A hit means that the Europe PMC
lite record carried the text-mined accession flag at retrieval. It does
not establish the accuracy or scientific value of a link. The target,
journal groups and title models changed. This is a test of transfer of
archived programs, not a new test of agent learning.

A screening program first observes two groups of eight labeled articles.
It combines four title rankers and chooses a pair in a final group of
eight without seeing their flags. An outer decision chooses among three
programs. The three see the same support, ranking inputs and two-article
budget. The outer decision can restore the last displaced program.
Restoring a ranker *inside* a program is a different decision.

We replayed all 27 outer decisions from generations two through four
of nine archived lines. Each decision offered three different programs.
The archive contains 36 programs and 26 distinct ordered triples. The
historical actions were 6 keeps, 19 installs and 2 restores. All three
alternatives used the same mixing formula in 22 decisions. In 14, the
displaced program was the initial version. These actions came from the
earlier study. They were never chosen in response to the new journals.

## The information available for learning

The primary analysis assigned one of the 27 decisions by hash to each
block of 24 articles. In 96 blocks the three programs selected identical
pairs. In the other 36, they selected two different pairs. Among those
36, changing articles changed the number of hits in only 11. There was
a unique best action in seven blocks.

| Action | Sole wins | Harmful if taken | Taken and harmful |
|---|---:|---:|---:|
| Keep | 2 | 6 | 0 |
| Install | 1 | 3 | 2 |
| Restore | 4 | 4 | 0 |

Each cell counts journal groups with at least one such case, out of 68.
Keeping is harmful if it misses a gain. A switch is harmful if it falls
below keeping. A switch may miss the maximum without causing that loss.
The [decision criteria](criteria.md) distinguish the two definitions.

A counterfactual control reassigned whole triples of returns across
journals while preserving the historical decision and the joint
overlap of the three article pairs. Of 132 blocks, 117 could exchange
feedback with another journal. Although 81 triples changed, only nine
optimal action sets changed, across seven journals. Across all feasible
donors, at most eight journals could change optimal sets. Just 2 of 50
displayed conditional summaries changed. Unweighted means by decision
were mathematically invariant. Showing only those means would have given
the two study arms identical feedback.

Two diagnostic designs show why the controls matter. Choosing the most
diverse offered pairs before revealing target flags increased the number
of journals with changed optimal sets to 24. Yet there were still no
exercised harmful restores. Pooling different menus by historical action
in the primary sample changed optimal sets in 15 journals, but it also
changed the payoff distributions of 23 menus. It perturbs the perceived
quality of the programs themselves. Neither analysis replaces the primary
one.

## What a stronger selector could achieve

For a reference comparison we replayed all 27 decisions on every block,
giving 3,564 correlated decisions. Only **one** had three distinct article
pairs. All three choices gave the same score in 3,178. Restoring won
outright 118 times across 21 blocks from 16 journals. The historical
action never took those wins. Only six journals had an exercised harmful
restore even with exhaustive replay.

| Selection procedure | Hits per two articles |
|---|---:|
| Keep the active program | 0.7744 |
| Install every proposal | 0.7744 |
| Restore every predecessor | 0.7803 |
| Replay the archived action | 0.7728 |
| Learn a common gain for each switch | 0.7726 |
| Also learn effects for each menu | 0.7516 |
| Also use pair differences and starting-version flags | 0.7585 |
| Starting program | 0.7853 |
| Word odds | 0.8126 |
| Adjacent word-pair odds | 0.7632 |
| Character trigram odds | 0.8500 |
| Word logistic regression | 0.7844 |
| Hindsight best of three within each decision | 0.8293 |

Means give equal weight to journals, then blocks within journals, then
decisions within blocks. The [supervised controls](supervised.py) train
on all other journals, with more feedback than in the primary design.
Their gains over keeping were negative. These comparisons describe the
sample. The repeated folds are dependent.

## Exploratory analysis of the missing alternatives

After inspecting the [primary results](results.json), we asked why the
best single ranker surpassed even perfect selection within each decision.
The [exploratory analysis](exploratory.md) uses the same development
outcomes. The difference of 0.0207 favored the character ranker in 15
journals, tied in 42 and favored the within-decision upper bound in 11.
Deleting any one journal left a positive difference. Of 2,278 possible
two-journal deletions, 27 reversed its sign. Equal weighting of blocks
reduced the difference to 0.0056. A selector free to pick **any** of the
36 archived programs with hindsight reached 0.8662. The advantage of
the fixed ranker is specific to the restricted choice.

In 13 blocks from ten journals the character ranker outscored **every**
archived program. In 12, even opening every program's internal choice
among its active, proposed and displaced rankers could not recover
the score. Nine of these 12 had a tie between the word and character
rankers on the first support group. In three the character ranker
trailed. The archive activated character ranking only after a strict
lead. Only one of the 13 losses could be repaired by choosing differently
among the internal options actually offered.

| Prior history supplied to the author | G0 | G1 | G2 | G3 | G4 |
|---|---:|---:|---:|---:|---:|
| Matched | 0.7853 | 0.7607 | 0.7735 | 0.7689 | 0.7616 |
| Reassigned | 0.7853 | 0.7791 | 0.7708 | 0.7796 | 0.7671 |
| Uninformed | 0.7853 | 0.7821 | 0.7776 | 0.7776 | 0.7785 |

The matched versions lost ground from G2 to G3. Their largest decline
here occurred from G0 to G1. A universal third-generation failure is
inconsistent with these trajectories. No author revised a program on
these outcomes.

We compiled four additional programs that directly selected each fixed
ranker's top two articles. They use the existing expression language.
In every fold we excluded one journal, divided the remaining journals
into four waves and updated a stack by cumulative audited performance.
A challenger came from the current wave. Keeping, restoring or installing
was decided on the accumulated training journals. Each static selector
used all training journals at once.

| Candidate library | Wave 1 | Wave 2 | Wave 3 | Wave 4 | Static |
|---|---:|---:|---:|---:|---:|
| 36 archived | 0.7915 | 0.7753 | 0.7949 | 0.7226 | 0.7236 |
| Four direct rankers | 0.8050 | 0.7903 | 0.7795 | 0.8500 | 0.8500 |
| Combined | 0.8050 | 0.7903 | 0.7795 | 0.8500 | 0.8500 |

The libraries restrict the challengers. The starting program remains
eligible for retention or restoration in every sequential comparison.
The combined procedure and its static control both selected character
trigrams in all 68 folds by the end. The recovery is consistent with
access to a strong fixed choice. It gives no evidence that repeated
revision improved the ability to learn. The libraries used equal
article counts but different numbers of program evaluations. The
investigators knew the overall results before designing this comparison.

## Data, failures and reproducibility

[Sampling](sampling.md) was fixed at `4944ea3`. The [search amendment](acquisition.md)
at `b6a8910` followed two incomplete February pages. The
[primary analysis](design.md) at `8f96c72` and
[interpretation rules](criteria.md) at `8db8adb` preceded scoring.
[Search receipts](ranges.jsonl) were fixed at `cf48696`. Primary results
at `246ea94` preceded the exploratory diagnosis.

The six publication months yielded 38,849 records. Monthly totals from
February to July were 5,830, 6,520, 6,460, 6,489, 6,720 and 6,830.
The first five sum to the original count of 32,019. The 67 range
responses include split nodes, whose records were never used. One HTTP
503 was retried successfully. The two earlier short page failures and
their stops remain in [the original ledger](pages.jsonl). There were
no new experimental author requests or author inference tokens. Usage for
the archived authors remains with the [earlier experiment](../revision-calibration/README.md).

There were no repeated article numbers, 19 records with repeated
normalized titles and four records with repeated nonempty DOI values.
These counts can overlap. Of 2,854 training records, 1,172 carried the
index flag. The development roster had 9,640 articles from 1,483 groups.
Only 68 had a complete block. Incomplete tails accounted for 6,472
unused articles, including journals without any complete block. The
3,168 articles in complete blocks included 508, 504 and 469 hits among
the 1,056 articles in each successive pool. The first pool boundary
fell on tied dates 48 times and the second 50 times. Only 45 journals
had at least one block with both date boundaries strict. These data
cannot reconstruct index status at the historical publication date.

The [anonymous blocks](blocks.json) contain rankings and flags only.
The [release manifest](bundle.txt) includes the exact prior programs,
ranker source and language interpreter. Live index results may change.
Temporary features and grouping keys are excluded. The offline check
reproduces the analysis from ranked blocks, checks the collection
receipts and validates the program choices with a second implementation.
It does not regenerate the source records from the projections.

Use Python 3.12 or later from this directory in the repository or
in an extracted release. The checks require only the standard library.

```sh
python -B -E -S -W error reproduce.py
python -B -E -S view.py ../../../audit.html
```

The second command creates a local Chinese interactive report and
refuses to overwrite an existing file. A fresh source collection
requires a separate work area without the recorded ledgers, the
specified scratch parent directory and live access to Europe PMC.
The [collector](ranged.py) and [projection](project_blocks.py) are
provided for inspection. Do not append new queries to the release.

The support screen failed. Reserved journal groups, later months and
the earlier expert evaluation remained outside scoring. The next
study needs independently authored proposals with credible alternatives,
a direct fixed-method control, and independent evidence that switching
and restoring can help or hurt. A future study must separate the benefit
of adding a strong method from any benefit of learning to revise it.
