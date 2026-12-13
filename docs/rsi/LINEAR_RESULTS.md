# Does the LINEAR agent improve its update rule?

[Locked protocol](LINEAR_RQ3.md) · [Prediction receipt](linear_rq3/prediction_receipt.json) · [Survey](https://doi.org/10.1088/0004-6256/146/4/101)

The four checkpoints provide **no evidence of sustained improvement in the ability to update**. The agent accumulated a much better period solver. When each update rule started from the same solver, the last recovered 1,305 of 1,600 catalogue periods and the first recovered 1,308.

## What changed

The agent can replace an investigation in its ordered set of three alternatives. It diagnoses historical errors, proposes two revisions, and retains a revision only if it improves recovery on a separate historical selection block. The proposal algorithm and the vocabulary of edits remain fixed. This experiment tests a bounded astronomy agent. It leaves language models and the live Scientist service unchanged.

The 40 lineages used disjoint astronomical objects, with 2,880 objects for historical learning, 640 for fresh adaptation and 1,600 for evaluation. Each checkpoint received the same 16 labelled adaptation objects per lineage and predicted the same 40 withheld objects. These are new objects within one archival survey. The references are catalogue estimates derived from related observations. Withholding them in software controls their use during the experiment, without providing independent physical confirmation or an external blind trial.

## Results

The evolving lineage's accumulated solver rose from 54.69% recovery at G0 to 83.75% at G3. Keeping the update rule fixed while allowing the solver to change produced 83.88% at G3. Starting each rule afresh is the key comparison. At G0 through G3, one update improved on the common starting solver by **27.0625, 27.0625, 27.0000 and 26.8750 percentage points**, respectively.

The following changes compare G3 with G0 in each paired advantage. Intervals use 50,000 resamples of whole lineages with the prespecified Bonferroni adjustment across 15 contrasts at nominal 95% family coverage.

- Against the frozen rule, the change was **−0.1875 percentage points** (interval −1.3125 to +0.8125). The linear trend was −0.0625 points per generation (−0.4000 to +0.2438).
- Against the mean of the 15 shifted-feedback controls, the change was −0.3042 points (−1.3625 to +0.5792).
- Against the mean of the three alternatives without feedback, the change was −4.5000 points (−7.4723 to −2.0000). The alternatives themselves improved on average, narrowing the advantage of choosing one with feedback.

None of the nine adjacent changes had a positive lower bound. The principal interval includes both a modest benefit and a modest loss. Six assigned light curves lacked sufficient observations or time span. All six stayed in the study, including four counted as misses in every evaluation arm. Rejected proposals, evaluation misses and observation failures are separate records.

### Mechanism check after scoring

Of 240 proposed revisions in the evolving arm, 18 were adopted (13, 2 and 3 across rounds). Eighteen lineages changed their rule once and 22 never changed it. After each first adoption, 28 further rounds produced 56 proposals. In 53 cases the revised and incumbent rules selected the same solver on calibration data. The other three selected solvers with fewer correct periods on historical selection data. This left no lineage with a second accepted revision.

After resetting to the common solver, 31 evaluation objects changed from miss to hit between G0 and G3, while 34 changed from hit to miss. Five lineages gained hits, five lost hits and 30 had the same count. These descriptive counts help explain the limited opportunity for repeated changes. They were computed after opening the scores and do not change the test.

## Reproduction

From the repository root, use Python with NumPy. The scored run used Linux, Python 3.12 and NumPy 1.26.4. Supply the two original files specified in the [plan](LINEAR_RQ3.md) from the [pinned astroML archive](https://github.com/astroML/astroML-data/tree/869ca28294159d4c6302c1e63b9402bd54abf29f/datasets). The reader verifies both checksums. Keep input files and run outputs outside tracked source.

```sh
set -eu
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
INPUT=/path/to/linear
mkdir -p research_runs
RUN=$(mktemp -d research_runs/linear.XXXXXXXX)
CAT="$INPUT/LINEARattributesFinalApr2013.dat.gz"
python -m scripts.rsi.linear.observations "$INPUT" "$RUN/measure" --workers 3
KEY=$(python -m scripts.rsi.linear.study seal "$CAT" "$RUN/measure" "$RUN/ledger")
printf '%s\n' "$KEY" > "$RUN/seal.sha256"
(cd "$RUN" && sha256sum measure/*.json* ledger/*.json)
```

Compare the split, history, predictions and failures with the public pre-score receipt at commit `4d44a73c`. The protocol was committed at `2cbeb65f`. The initial predictions at `04865987` were reproduced after a numeric type-check style change. The scored seal was `fcd1a4f30d0e5b0250c2815ecc327fe9ce0d187b4ec4dc2d674d172f91937d85`. A Windows replay with Python 3.14 and NumPy 2.5.5 produced a different intermediate photometry digest and corresponding seal. The split, history, predictions, failures and both lineage score files matched byte for byte. Every numerical entry in the summary was identical. Keep each run's own seal.

```sh
python -m scripts.rsi.linear.study score "$CAT" "$RUN/measure" "$RUN/ledger" "$KEY" "$RUN/score"
(cd "$RUN/score" && sha256sum strict.json harmonic.json)
```

Expected SHA-256 digests for the per-lineage files, in that order, are
`47f3d56546b157dcef52202f5d027d7a35d59bfdb0521be983ba4aa6666e0622` and
`d291a7415e231afa8b0855036479049bca5f7a71425025d06b277e4fcff67ea3`.
The scorer checks the recorded history and regenerates predictions before reading evaluation periods. The ledger contains all proposals, compulsory frozen-arm rejections and task failures. The score directory contains object outcomes, both lineage tables and the full set of contrasts. Use a fresh directory for every replay. Future policy development needs a new evaluation sample.
