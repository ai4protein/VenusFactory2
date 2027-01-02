# Reproducing the decision experiment on invented records

The tests use no article archive, provider account or API key. Use a
full checkout with Git line endings respected, Python 3.11 or 3.12 and
NumPy installed in that interpreter. Run these commands from the
repository root. Temporary storage must be outside the repository.

```sh
python -B -I docs/rsi/revision-external/checks.py examples
python -B -I docs/rsi/revision-external/checks.py replay --workers 2
python -B -I docs/rsi/revision-external/checks.py pipeline --workers 2
```

The first command verifies method files and checks the interpreter,
collection fixtures, delivery rules and accounting. The second repeats
those checks and compares the output of two forecast implementations
with the [recorded digest and totals](rehearsal_followup.json). The
third starts in another temporary folder and exercises the entire
sequence through scoring, uncertainty estimates, shorter histories
and late gains. It creates five invalid drafts on purpose and checks
their treatment in 153 writing slots. The 600 synthetic targets
generate 91,800 histories. Repeated choices on one target share
observations and do not increase the number of independent targets.

The tests read [checked earlier programs](../revision-transfer/check_pipeline.py)
and [adapt](checks.py) the file locations and field names for this
sample. They reconstruct the methods from a list of 333 files. A missing
input, unexpected replacement or changed digest stops the check.
The [setup tests](../../../tests/rsi/test_review_external_setup.py)
also compare scoring sources byte for byte with their earlier versions.

## Inspecting the exact executable files

For an audit, create two empty absolute directories outside this checkout.
In the commands below `METHODS` and `TOOLS` stand for their respective
paths. The first directory holds the methods and the second holds five
files for reproducing and reading the synthetic checks.

```sh
python -B -I docs/rsi/revision-external/prepare.py "$METHODS"
python -B -I docs/rsi/revision-external/prepare.py "$METHODS" --verify
python -B -I docs/rsi/revision-external/checks.py tools --directory "$TOOLS"
python -B -I docs/rsi/revision-external/checks.py tools --directory "$TOOLS" --verify
```

Only the first invocation for each directory writes files. Verification
checks the assembled files and reads both simulation receipts when
checking the tools. The method manifest has SHA-256
`d806f8c6731b81efe5e18c7633814f6cb762b8f9df9e3b6b4d56e6c075fc14d7`. Neither the digest nor a passing
test establishes a benefit of historical feedback on fresh papers.
The [sampling plan](SAMPLING.md) specifies the independent criteria
for making that assessment.
