# Keeping the final assessments separate

The [statistical comparisons](HYPOTHESES.md) and the [number and order of model requests](WRITING.md) were fixed before any program was requested. This page describes their implementation. Its code was developed in a separate worktree using fictitious records. The writing process has no dependency on the scoring modules in this directory.

## Two forms of separation

1. A pair had to have two eligible editor reports before it could enter [the cohort](COHORT.md). The eligibility readers parsed the controlled terms to establish that each was single and recognized. They did not project their values or compare them. The later assessments were not literally absent from the publisher's archive. The separation is in what was computed and what the writer could see.
2. Before any later features may enter the forecasting experiment, the gate verifies the entire series of 180 closed requests. The intake reads version one of 131 pending manuscripts and 230 targets. Two selection algorithms must agree. Only for the union of the selected library cases may the intake request version two. For each such observation it first checks that its date of completion predates **every** target to which it contributes. Nine manuscripts without adequate earlier observations cannot appear in either input. No terminal manuscript supplies another terminal manuscript with an observation.

For the later comparison, the four earlier cases are selected without using whether their ratings changed. The most frequently reused observation is determined before scoring. At each prediction the available prior outcome mapping is limited to observations with sufficiently early dates. Repeated use of a publication is reported. It is not an additional independent target.

## Forecasts, verification and scoring

[The first implementation](terminal_paths.py) uses the Scientist reviewer. [The second](verify_terminal.py) reconstructs each program from strings, evaluates its polynomials and maintains a separate stack and credit history. Both consume the same independently checked reference forecasts. The primary program and its numerical check must agree on all options at each decision, the incumbent, the reviewer, the chosen action, the two credit values and the terminal probability. A return in the empirical comparison changes the next common menu. The advice of an evaluated program cannot change that menu.

The [private forecast ledger](forecast_ledger.py) contains one line per target. In each of 12 writing blocks there are 15 distinct writing opportunities including the shared versions. The resulting 41,400 evaluations reuse the same 230 outcomes. They are not 41,400 independent manuscripts. For each opportunity record the cold and corrected predictions and the nine policy trajectories in the [analysis plan](HYPOTHESES.md). Add two trajectories per writing block at paired G5 to exchange the review and credit equations with G3. Check every intermediate prediction and menu, including probabilities for actions that were not taken.

The first pass appends each record only after both calculations agree for that manuscript. A subsequent pass reconstructs the decisions from the stored programs and compares them with the existing file. A content hash ties the private file to the public commitment. The [outcome entry point](target_changes.py) requires the replay commitment and reruns the numerical verification before asking for any target's second assessment. Project only a zero or one per target. Retain the article keys, exact dates, individual changes and input features outside the source tree. This design protects the analysis order within this implementation. It does not constitute a third-party blind trial.

## Checks without manuscripts or a model

From this directory, run the following with the repository's Python environment. Use the normal unoptimized interpreter. The unit tests use only the standard library.

```sh
python -B -S -m unittest -q test_terminal test_forecast_ledger
```

To recheck the full simulated grid, set `VF2_REVIEW_CACHE` to a disposable, empty absolute directory outside the checkout with at least 100 MB of free space. The following command creates and discards a temporary file of simulated forecasts. It does not read the private calendar, publisher XML, actual model responses or outcomes.

```sh
python -B -S rehearse_forecasts.py --check
```

The simulated grid includes missing proposals. It checks the paired numerical replay and the number of target histories. The unit tests cover stage order. Do not interpret simulated probabilities as empirical findings. The separate [public checks](README.md) cover how the development sample was constructed.

## With the original private archive

The evaluation uses two absolute local paths described in the [intake instructions](README.md). The stages below take the SHA-256 printed by their predecessor, starting with the final closed writing receipt. Use `--check` in place of `--record` to reproduce an existing artifact. Only the final command needs the second-version terms on the evaluation targets. Do not rerun a request to reconstruct a missing input.

```sh
python -B -S evaluation_gate.py --record specification "$G5_VERIFIED"
python -B -S evaluation_gate.py --record inputs "$SPECIFICATION"
python -B -S evaluation_gate.py --record predict "$INPUTS"
python -B -S evaluation_gate.py --record certify "$PREDICTION"
python -B -S target_changes.py --record "$REPLAY"
```

Record and independently check the numerical commitment before opening the outcomes. The public checksums do not contain the identifying data required to rebuild the private cohorts.
