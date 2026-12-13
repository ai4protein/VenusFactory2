# Scientist climate policies

[Study design](CLIMATE_RQ3.md) · [Pre-score receipt](climate_rq3/prediction_receipt.json) · [NOAA source](https://www.ncei.noaa.gov/monitoring-content/data/us/climdiv/monthly/current/)

Scientist can learn a climate forecasting policy from local history, save it and use it to propose and test new programs. The implementation runs offline through the Scientist command line. It makes no calls to a language model or deployment service. The study measures this bounded learning process on decadal temperature and precipitation.

## How the policy changes

The starting prediction is a ten-year monthly average. A program applies up to ten successive transformations using means, medians, exponentially weighted averages, trends, seasonal anomaly pooling and learned rescaling. Continuous weights, time windows, instruction order and program length vary. The starting grammar generates one to three instructions.

1. The generator compares each attempted forecast correction with the residual observed in the next decade. It projects that residual onto the correction and retains up to two new templates per round, including reversals and contractions of unsuccessful proposals. Each template has a mutable window and expands with a new instruction. The grammar keeps up to eight templates. The last operation's transfer gain also changes future sampling weights.
2. The explorer selects six of twelve candidates before calibration feedback. It trades off distance from a preferred correction size against distinct forecasts. Observed transfer gains change the preferred size. A high failure rate increases the weight of diversity.
3. The decision rule starts by preferring the largest calibration gain. It fits a regularized linear model of transfer gain using calibration gain, correction size, movement toward the thirty-year mean and program length. It can keep the incumbent.

Every historical round updates the policy using forward errors. A proposal can teach the policy even when the decision rule rejects it. The interpreter and learning algorithms remain fixed. The policy never runs arbitrary source code.

## Learn from a local record

From the repository root use `python scripts/rsi/run_autonomous_research.py climate --help`. The same commands are available with `PYTHONPATH=src python -m agent.scientist.climate` using Python 3.12 and NumPy. Run in a fresh directory for outputs. Keep historical and test files separate.

A block is a JSON object with four fields. Use a four-digit NOAA climate division string in `division`, either `temp` (°F) or `rain` (inches) in `task`, an integer `first_year`, and a `values` array with one row per consecutive year and 12 finite numbers from January through December. Each annual temperature row holds monthly mean temperatures and each precipitation row holds monthly totals.

- **learn** consumes 50 years from one division. The first 30 form the forecast context, the next ten are calibration and the last ten measure transfer. To extend a record, advance the start by 20 years and keep the 30 overlapping rows identical. The command checks the parent digest and replays its earlier decisions before writing a new file. Retain every checkpoint and its printed digest.
- **forecast** takes 40 years from a separate adaptation division and the last 30 of those calendar years from a third division in the same state. The ten adaptation labels must follow the historical record. The output contains the selected program, candidate trail and forecast of the next decade's 12 monthly means. Applying a policy leaves the history unchanged.

```sh
set -eu
export PYTHONPATH=src OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
V1=$(python -m agent.scientist.climate learn episode1.json version1.json)
V2=$(python -m agent.scientist.climate learn episode2.json version2.json --parent version1.json --checksum "$V1")
python -m agent.scientist.climate forecast version2.json "$V2" adaptation.json context.json forecast.json
```

## Replay the registered comparison

Place the two original files from the [plan](CLIMATE_RQ3.md) in `INPUT`. The reader checks their content hashes. Later monthly NOAA releases can contain revisions. The reference run used Python 3.12.0, NumPy 1.26.4 and single-thread numerical libraries on Linux. Use the same environment for byte comparisons. The ledger includes floating-point sufficient statistics.

```sh
set -eu
export PYTHONPATH=src OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
INPUT=/path/to/noaa
mkdir -p research_runs
RUN=$(mktemp -d research_runs/climate.XXXXXXXX)
KEY=$(python -m agent.scientist.climate seal "$INPUT" "$RUN/ledger")
printf '%s\n' "$KEY" > "$RUN/key"
(cd "$RUN/ledger" && sha256sum *.json *.jsonl)
```

Compare these digests to the public receipt at `bd923a35`. The design was committed at `243bec57`. The scorer first checks the code, data and split, then replays every policy change and prediction. Only after the replay matches does it parse the 2015–2024 evaluation outcomes. Use a separate directory for each run.

```sh
python -m agent.scientist.climate score "$INPUT" "$RUN/ledger" "$KEY" "$RUN/score"
```

The ledger files `history.jsonl` and `adaptation.jsonl` retain all proposals, probes, decisions and historical transfer errors. `failures.json` records invalid inputs or absent forecasts. A valid forecast that failed to beat the incumbent appears in its trial record. `outcomes.json` retains losses for every assigned task. `rows.json` and `summary.json` contain the regional analysis inputs and results.

## What the five checkpoints showed

**The evidence does not support sustained improvement.** Lower standardized absolute error is better. The joint policy achieved 0.384815, 0.395617, 0.402730, 0.401254 and 0.391701 at G0 through G4. The frozen policy remained at 0.384815. The ten-year starting forecast scored 0.404257 and the thirty-year mean scored 0.418775. Updating once from the common starting forecast reduced error at both G0 and G4. The extra gain from changing the update policy was −0.006887 at G4 relative to G0 (adjusted interval −0.022623 to +0.007683).

Only the last of the four adjacent changes had a positive lower bound. Its gain of 0.009553 (0.001520 to 0.017998) followed an initial loss of 0.010802 (gain interval −0.019807 to −0.003314). The G4 comparison to success-only learning was −0.002730 (−0.020158 to +0.015404). That control also received fewer usable examples. The comparisons with learning just the generator, explorer or judge all included zero.

Temperature error rose from 0.433471 to 0.455383. Precipitation error fell from 0.336158 to 0.328020, above the thirty-year precipitation mean's loss of 0.308881. These task-specific results are descriptive. Nine spatial blocks and a single common future decade limit generalization. The data are historical estimates available in a public archive, with no prospective or independently secret test.

### Descriptive mechanism checks

Of 2,160 probed historical proposals in the joint arm, 983 failed to improve on the starting forecast. They contributed 150 of 720 new templates. Of 4,320 proposals generated at G1 through G4 on fresh adaptation blocks, 453 directly used a template derived from a failure, with 18 of those selected. The final choice changed at least twice on 83 of 90 trajectories. The changes affected 426, 369, 377 and 409 of the 498 evaluation forecasts on successive transitions using an absolute threshold of 1e−8 in any month. These changes demonstrate behavioral adaptation. They do not establish better scientific decisions.
