# Reproduce the decisions from the numerical release

Start with the [research question](QUESTION.md), the [results](RESULTS.md)
and the [comparisons specified before writing](COMPARISONS.md).
The commands below run from the repository root. Use a fresh checkout of
one revision with LF line endings. The checks run offline on a CPU. They
do not invoke Codex or require an API key.

## Check a decision first

```bash
python -B -S scripts/rsi/evaluation/trace_coverage.py supplements
python -B -S scripts/rsi/evaluation/trace_coverage.py text --generation 3 --review common --json
```

The first command follows the active sequence for journal 0, writing
block 0 and G5 with correctly paired feedback. Look at the known flags,
the reviewer and the choices before reading the observed flag and loss.
The second command gives the arithmetic behind each recommendation at G3
on the fixed menus. On these menus, the earlier lookup results determine
which options appear next. The recommendation itself cannot change them.

The [trace reader](../../../scripts/rsi/evaluation/trace_coverage.py) rebuilds
all 180 paths for one journal, verifies their joint digest and checks the
selected row of loss values. Journal positions are zero-based within each
task. Block numbers run from 0 to 11, and checkpoints from 1 to 5.
Change `--arm` to `displaced` or `withheld` to examine a different writing
history from the same initial draft. The [example guide](ILLUSTRATIONS.md)
defines the units, the timing of observations and the order for finding
an error. The reader can also find the first instance of a specified error.

```bash
python -B -S scripts/rsi/evaluation/trace_coverage.py text --find wrong_return
```

The search returns an explicit absence if it finds no such error. The
choices are `wrong_install`, `wrong_return`, `false_refusal` and
`missed_return`. The search may need to reconstruct every journal.
A costly choice on one article need not worsen the terminal forecast.

## Check the full study

```bash
python -B -S scripts/rsi/evaluation/audit_coverage.py
python -B -S scripts/rsi/evaluation/audit_coverage.py --paths
python -B scripts/rsi/evaluation/audit_coverage.py --resample
```

The [audit command](../../../scripts/rsi/evaluation/audit_coverage.py)
checks the earlier [sample shortfall](../citation-refresh/SAMPLE.md),
the two Europe PMC tasks and the [Crossref sample](../deposit-coverage/SAMPLE.md).
It prints separate rows for the shared first drafts and each continuation.
It reconciles every round and condition with the underlying cells, so
offsetting mistakes can be detected even if the grand total is unchanged.
It also counts journals with zero, eight or an intermediate number of
positive flags across the eight records. A separate line counts how many
of the four later flags per journal differ from its first support flag.
These two descriptive checks were added after opening the outcomes.

| Option | Additional work |
| --- | --- |
| No option | Check the published sources, assignment totals, expenses, comparisons, limits before scoring and error counts. |
| `--paths` | Rebuild the writing requests, forecasts, actions, forced alternatives, exchanges of functions and updates after errors. Compare the regenerated decisions and costs with the release. |
| `--resample` | With NumPy, reconstruct the paired uncertainty intervals. For the two original tasks, replay every combination of the four later flags and verify the bounds on the lower endpoints. |

The two options can be combined. Keep `-B` to avoid writing bytecode.
The standard library suffices for the first two commands. For resampling,
omit `-S` so that Python can find NumPy. On a shared computer, using one
BLAS thread can reduce the cost of the small matrix multiplications.

## Where a result comes from

| Question | Material and interpretation |
| --- | --- |
| What did each writing opportunity produce? | [Program table](programs.csv) and [usage](USAGE.md). The arms share the first round. The formulas use the [numerical language](writer.md). |
| What could the reviewer see? | [Inputs](observations.json) contain the earlier flags. [Decision digests](decisions.lock) and their [independent replay](decisions_replayed.lock) precede the [later flags](outcomes.json). The [separation rules](SEPARATION.md) define the order. |
| Which loss is shown? | [Supplement cells](cells_supplements.csv), [text cells](cells_text.csv) and the [units](MEASURES.md). The rows repeat each journal across blocks, writing histories and generations. A cell is not an independent article. |
| Did a better proposal lead to a better choice? | [Means](means.csv), [paired contrasts](comparisons.csv) and [ranges before grading](attainable.csv). Compare the conditional forecast, common-menu decision and full procedure separately. |
| Did mistakes affect the next action? | [Error update comparisons](credit_costs.csv) isolate the last credit update after a completed choice. See [the intervention](ERRORS.md) for which observations can be paired across generations. |
| Which part of a revision mattered? | [Forecast and review functions](function_changes.csv) and [changes to available offers](offer_changes.csv) compare earlier and later programs at the [same observations](PARTS.md). |
| Did a favorable next result last? | The [supplement](horizons_supplements.csv) and [text](horizons_text.csv) tables compare the next observation with the [terminal consequence](HORIZON.md) of changing one choice at G5. |

The public reconstruction starts from anonymous numerical features, outcomes
and submitted rules. It checks internal consistency. Verifying membership
against the original articles or confirming individual service transactions
would require the saved source records and receipts. A new query to a live
index can return a different sample.
