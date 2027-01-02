# Forecasting changes in editorial assessments

When a literature alert quotes an editor's assessment, which records should we recheck after revision? This retrospective study asks whether Scientist can learn from earlier errors on that task. The outcome is a change in the strength-of-evidence term between two eLife Reviewed Preprints.

[Results](RESULTS.md) · [Decision changes](DECISIONS.md) · [Value of observations](FEEDBACK.md) · [Writing costs](USAGE.md)

In 230 later papers, the reduction in loss from four observations declined by 0.007256 Brier units between the first and fifth drafts. A fifth-generation reviewer outperformed selection by earlier loss on identical options. The comparison with the first reviewer remained inconclusive.

[Why did the gain fall?](corrections/README.md) A post hoc analysis examines how far each probability moved and whether the adjustment pointed towards the eventual outcome. The decline was largest at the first revision. The later difference between G3 and G5 remained uncertain.

## Check the published results

Run these commands from the repository root. The first uses the standard library. The second also requires NumPy and recomputes the 50,000 paired resamples. Both work without a language model, network access or an article archive.

```sh
python -B -S scripts/rsi/evaluation/audit_assessment.py
python -B scripts/rsi/evaluation/audit_assessment.py --resample
```

The [public reader](../../../scripts/rsi/evaluation/audit_assessment.py) verifies the chain from the scheduled requests to the summary tables. It checks the point estimates, denominators, decision criteria and previously computed bounds. The extended check recomputes the intervals, including the comparisons of correction gains and token allowances. Neither command can reconstruct the original provider calls or match the individual manuscripts from the public tables.

[Monthly observations](observations.lock) cover 22 months. The last contains one manuscript. Each month is represented by its ordered position. The loss totals in a group of one can reveal the binary change for that group. The tables omit names, identifiers, article text, full dates and mappings to source articles. They support arithmetic checks without promising anonymity.

| Question | Where to look |
| --- | --- |
| Which articles qualify and what was known at the cutoff? | [Question](QUESTION.md) · [Cohort and chronology](COHORT.md) · [Development sample](ADMISSION.md) |
| How did Scientist propose, judge and undo revisions? | [Methods](DESIGN.md) · [Feedback and budget](WRITING.md) · [Writer instructions](writer.md) |
| What distinguishes better forecasts from improved learning? | [Comparisons](HYPOTHESES.md) · [Prediction replay](EVALUATION.md) · [Limits of the comparisons](SEPARATION.md) |
| How are observations and errors counted? | [Statistical calculations and file guide](STATISTICS.md) |

## What would count as learning?

A better forecast can come from a better starting rule or from using earlier observations more effectively. On each manuscript, compare the same program before and after four observations. Then compare these gains across revisions. For decisions, give different reviewers the same options. A second experiment lets an accepted version review the next proposal, so a good final result can depend on an earlier choice of reviewer.

The [main criteria](HYPOTHESES.md) were fixed before any model call. We also prepared three explanatory comparisons during writing, before computing the later outcomes. They use the same forecasts and do not add independent manuscripts.

| If the program improves… | A check on that interpretation |
| --- | --- |
| Did the four observed outcomes help? | [Average over all 16 combinations](OBSERVATIONS.md) to keep corrections available without observing those outcomes. |
| Did its most recent mistake change the next choice? | [Remove just the error code](LAST_ERROR.md), then the outcome signals in the credit update. Hold the earlier actions and the options fixed. |
| Could readers obtain the improvement with the same token allowance? | [Compare the last affordable drafts](TOKEN_BUDGETS.md) under common limits for total tokens and for output tokens. |

The [separation check](SEPARATION.md) asks which criteria the committed predictions could possibly meet under any assignment of later outcomes. A feasible criterion may still lack statistical precision.

## Run the examples

Start in this directory. The following checks use simulated inputs, no article archive and no model requests. Use a Python interpreter with assertions enabled. These two commands use only the standard library.

```sh
python -B -S -m unittest -q test_admission test_writing test_terminal test_forecast_ledger test_resource_use
(cd source && python -B -S -m unittest discover -q)
```

For the full suite, use the repository Python environment with NumPy. The optional `--resample` flag also checks the bounds on all 50 criteria using 50,000 simulated draws. The figures printed by this command concern artificial examples.

```sh
python -B check_examples.py --resample
```

[The example runner](check_examples.py) stages the [original simulation inputs](example_inputs.json) in a new temporary directory. It passes the NumPy directory to its child interpreters and excludes the private assessment directories and the Codex executable setting. Use this runner for the full suite. Direct discovery in a directory containing real receipts causes the original reservation test to reject an occupied slot. The [release tests](../../../tests/rsi/test_assessment_release.py) check the separate environments and the public reader. [The original request dispatcher](dispatch.py) can contact a provider when explicitly asked to issue a new experiment. Reproduction does not require running that command. The study leaves the online policy unchanged.

## Rehearse the entire comparison

[The full example](worked_example.py) constructs all 230 fictional targets and the 180 illustrative programs, including missing drafts. It checks both forecast implementations, calculates the ranges of attainable effects, removes [individual error signals](LAST_ERROR.md) at the last update, then calculates losses and verifies the public tables. It uses the same probability, review and scoring code as the study. The calendar, papers, feedback and policies in this example are artificial.

With NumPy installed, pass a writable temporary directory outside the checkout with at least 100 MB of free space. The command takes several minutes. On Linux, for example, run the following.

```sh
python -B worked_example.py /tmp
```

The program removes its own temporary ledger and prints a SHA-256 digest of the simulated tables. It does not write trial reports to the checkout.

## Order of evaluation

The original [development checks](ADMISSION.md) and [writing protocol](WRITING.md) precede the five generations. [The last writing receipt](verified_g5.lock) closes all 180 requests. The [specification](evaluation.lock) and [analysis plan](analysis.lock) identify the methods and inputs used in the following steps.

1. Build the [earlier observations](observations.lock) from eligible dates and initial versions. Save [predictions](prediction.lock) for every strategy. Require a second implementation to agree on every intermediate choice and probability in the [replay](replay.lock).
2. Before comparing the target assessments, seal the [attainable ranges](separation.lock), [last-update decisions](signals.lock) and [forecasts under all 16 outcome patterns](response.lock). The last two are additional explanatory comparisons. The original criteria remain fixed.
3. Count [later changes](outcomes.lock) and calculate [primary scores](statistics.lock), [error consequences](signal_cost.lock), [the two components of the correction gain](conditional.lock) and [cost comparisons](budget.lock). The scripts verify a previous record without replacement using `--check`.

These steps required the original local archive. See [evaluation](EVALUATION.md) for the primary calculations and [the statistical guide](STATISTICS.md) for units. A digest is a check on the contents of a file. Reproducing the complete allocation also requires the earlier records of manuscript overlap.

## Implementation checks

The examples cover same-day ties, missing positions in the fitting sample, all four offer orders and rounding at the opportunity threshold. The following problems surfaced during verification.

| Check | Observation and correction |
| --- | --- |
| Admission | Two tests failed before reading any outcomes. A floating-point zero from an empty sum could not be added to a decimal. The [independent fit](independent.py) now uses an exact fraction for this residual. The first file had SHA-256 `679e8a1841ccb6ce0962a3e52f8a8b270ca661871d2abed0a87232582c9eb4e6`. |
| Empty offers | A test expected an installation at a slot with no offer. The [reviewer tests](../../../tests/rsi/test_dated_review.py) check the empty slot before supplying an offer. |
| Import order | Loading an earlier client first could select a different study's input reader. The dispatcher restores the prior import path. [The test](test_consumption.py) checks both orders in new interpreters. |
| Linux reproduction | Importing the simulated client required NumPy via an earlier study. Installing NumPy alone left one cold import test failing because its child starts with `-S`. The example runner explicitly supplies the installed path. |
| Windows checkout | Two files used by the design check lacked a line-ending rule. [Git attributes](../../../.gitattributes) preserve LF for the reviewer and its test. A fresh checkout with automatic CRLF conversion reproduced the design digest. |
| Order of opportunities | The all-invalid simulated series initially supplied the public table order to the primary forecaster, which rejected it. The [test](test_conditional_gain.py) now checks both rejection of an out-of-order series and the fallback in the scheduled order. |

## Checking a released copy

The first complete package reproduced the results and intervals, then failed the simulated reservation test on Linux. The Windows simulation command also failed. The original test supplied an empty private directory but could still see the published G1 reservation. The runner now copies the files used in the earlier rehearsal without the later trial outputs. The original test and the check against replaying a real request are unchanged. The first release test matched source names containing `_g` as well as numbered receipts. The corrected test requires a generation number.

When adding a simulation test, list it in `example_inputs.json`. Missing tests stop the rehearsal. From the repository root, the following command checks the reader without NumPy, exercises isolation and verifies rejection of invalid paths.

```sh
python -I -S -B -m unittest discover -s tests/rsi -p test_assessment_release.py
```

## Reproducing the input screen

With a local Git repository containing the [pinned tree](source/file_index.py), its two Reviewed Preprints for the 12 format pairs, the unreserved first versions and the relevant second versions, check the primary screen from this directory.

```sh
python -B -S source/count_pairs.py "$VF2_REVIEW_XML/xml.git" --compare source/pairs.json
```

The full input screen requires the private historical inventories. After reproducing [the exclusion rule](COHORT.md), order the eligible entries by the zero-based position among the 3,886 first versions in `file_index.select`. Store triples of this position, the ordinal of the first date, and the ordinal of the second date in a single array called `chronology.local`. Use Python date ordinals, compact ASCII JSON with no spaces, no BOM and a single trailing LF. Its SHA-256 must match [the calendar commitment](source/capacity.json). This provides an input consistency check. A hash alone cannot reconstruct the historical exclusions.

Keep the two absolute directories `VF2_REVIEW_XML` and `VF2_REVIEW_CACHE` outside the repository. The former contains the local bare repository `xml.git` and the latter contains the private calendar. For source-backed checks use Git with `--no-lazy-fetch`. Missing objects are errors. Do not use a checkout with untrusted local configuration.

## Development gate

```sh
python -B -S admission.py admit
python -B -S admission.py recheck
```

The first command creates `development.local` and `admission.json` in the cache, refusing to overwrite existing files. The second rereads the same 280 pairs and recomputes the decision. It does not draw another sample. Only dated completions through the teaching cutoff may be read here. A negative decision is a valid result.

[The first reader](intake.py) counts words with a Unicode regular expression and [a second projection](source/second_fields.py) groups consecutive alphanumerics. Count `referee-report` and `author-comment` roles only among immediate sub-articles of version one. In the [fitted reference](reference.py), shrink towards the unrounded pooled rate. Round position rates before the sequential updates and regressions before the average. [The numerical check](independent.py) refits with 48-digit decimal arithmetic, reassigns neighbours by day and replays the comparison path. For the two named alternatives, count an error of commission only when that alternative is chosen and loses to keeping by at least 0.001. Count a refusal only when the reviewer keeps and the alternative would gain at least 0.001. The count of erroneous keeps is the union of the two refusals. A poor choice between two beneficial alternatives can have regret even when it does not meet these error definitions.

The Git commits in this series establish an order of computation. They do not constitute independent registration. Keep the source records, key mapping, private caches, manuscript content and system logs outside the public checkout.
