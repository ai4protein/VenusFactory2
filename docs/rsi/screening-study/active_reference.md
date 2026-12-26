# Supplementary comparison with iterative screening

This supplementary analysis specifies two references for the held-out review families. It was added after development began. It does not change the original trial, admission rules or primary contrast. Its purpose is to measure what an established screening algorithm can recover when allowed to update within each review.

## Shared starting point

Only reviews assigned to the test group and retained by the original eligibility rules enter the analysis. An existing trial seal and successful verification by `screen_release.read_test` are required. For each review, the evaluator verifies the archived source files, applies the original exclusions and checks the retained identifiers and labels. The known included paper is selected with the original deterministic seed rule. Its identity, the initial order and the common prefix must match the archived values exactly.

For a pool of *N* papers the total budget is floor(*N*/5). The first floor(*N*/10) papers include the seed and the highest ranked papers by the original seed cosine. The seed counts against the budget. It is excluded from both the numerator and denominator of recall. If the prefix contains no negative example, the evaluator continues down the initial order until both classes have been observed or the budget is exhausted. Each of these additional papers counts against the same budget. Neither arm can request an unseen negative by label.

## Two schedules

Both arms use the official [ASReview 3.3 package](https://pypi.org/project/asreview/3.3/) and its [active learning API](https://asreview.readthedocs.io/en/stable/technical/reference/asreview.ActiveLearningCycle.html). We specify the components explicitly. The ASReview TF–IDF extractor fits the titles and cleaned abstracts of the entire unlabelled candidate pool for each arm. This uses a known pool of texts, as in the original reference rankings. It does not estimate performance on papers that arrive later. Abstract tokens are ordered by their archived positions in memory.

Each fit uses a new multinomial Naive Bayes classifier with additive smoothing of one and balanced sample weights with ratio one. The classifier receives features and labels for screened papers only. The Max query strategy ranks unread papers by decreasing probability of inclusion. It uses a stable sort, so tied scores follow ascending lexicographic order of the work identifier. Python and NumPy seeds are set to 137 for each fit. No other review supplies training examples.

* **Fixed ranking.** After the common starting sequence, fit once and select all remaining places in a single batch.
* **Iterative ranking.** Divide those places into four batches whose sizes differ by at most one, assigning any extra places to the earliest batches. Before each nonempty batch, refit using all labels revealed up to that point. Reveal the batch only after its entire membership has been chosen.

When the budget ends before both classes have appeared, both arms stop at the same initial sequence. Iterative ranking has access to additional labels during selection and can fit four times. The arms have equal reading budgets and different computational costs. Differences between these references and the Scientist procedures cannot by themselves be attributed to improvement of an update rule across reviews.

## Evaluation

The outcome is recall among the eligible inclusions other than the seed, measured after the last budgeted paper. Average review recalls within each family, then average family means with equal weight. Report both means and the iterative minus fixed difference. Compare against the original study only on the same complete set of review families. Any failed review remains in the output with its error class. Incomplete coverage suppresses both overall estimates and returns a nonzero exit status. No reranking based on evaluation results is allowed.

The output contains identifiers, numeric outcomes, batch membership, environment information and the trial seal digest. It contains no titles, abstracts or model-generated responses. The offline workers disable the dataset loader's automatic HTTP cache initialization and block outbound connections during analysis. No external model or dataset is used by the script.

## Reproduction

The reference environment uses 64-bit Windows, Python 3.14.3, ASReview 3.3, NumPy 2.5.5, pandas 3.1.2, SciPy 1.18.1 and scikit-learn 1.10.0. The ASReview inference components can be used without its web application. From the repository root in PowerShell, with the isolated packages and locally archived input available, run

```powershell
$env:PYTHONPATH = (Resolve-Path ..\screening-validation\benchmark-deps).Path
python -B -m unittest discover -s tests/rsi -p test_benchmark_screen_active.py -v
python -B -m scripts.evidence_lab.benchmark_screen_active ..\screening-validation\raw --workers 2 --output ..\screening-validation\active_results.json
```

The test command uses synthetic reviews and simulated trial receipts. The evaluation command requires the sealed trial and a new output path. A single worker is also supported for machines with less memory.
