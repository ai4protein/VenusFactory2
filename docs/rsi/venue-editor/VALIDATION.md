# Software checks before outcome access

Code revisions `deac05e` and `cb960ff` specify allocation, scoring and the agent experiment. Revision `fe92e12` checks for a successful retry of every interrupted page. See the [incident record](INTERRUPTIONS.md) for failures including the initial Windows regression.

| Check | Windows, Python 3.14.3 | Linux, Python 3.12.16 |
|---|---:|---:|
| Venue study, before interrupted-read case | 60 passed | 60 passed |
| Venue study, with interrupted-read case | 61 passed | 61 passed |
| Repository regression selection | 1,147 passed, 2 skipped | 1,147 passed, 2 skipped |
| Subtests within the selection | 566 passed | 566 passed |

Both environments used NumPy 2.5.5 and pytest 9.2.0. Windows skipped the two Linux-specific checks in `tests/rsi/test_evidence_bridge.py`. Linux skipped the two optional ASReview checks in `tests/rsi/test_benchmark_screen_active.py`. The other environment exercised each skipped check. Windows reported warnings about the pytest asyncio setting and a deprecated HTTP test client. Linux reported one warning. The regression selection does not exhaust all possible website, browser or provider configurations. No hosted application was exercised.

On both platforms the SHA-256 of the canonical 40-file allocation and estimator digest map was `8757948d2b406cae6f5f1e7ce051d27f1dc050f6c43f1977eb61ff1231da6757`. This covers the split and historical exclusion dependencies specified in [partition.py](partition.py). Registration separately covers the agent and evaluation code.

## Reproduction

From the repository root set `PYTHONPATH` to the repository root and its `src` subdirectory, keep the scientific and test dependencies available, and set `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` for the regression selection. To run the study tests without private inputs or network access, change to this directory and run the following.

~~~sh
python -B -m unittest discover -s .
python -B -c "import partition as p; print(p.records.digest(p.source.encoded(p.bindings())))"
~~~

For the repository selection, run the following from the repository root. Use a module entry point in Windows to support worker processes.

~~~python
import json
from pathlib import Path
import subprocess
import sys

plan = json.loads(Path("docs/rsi/sibling-study/test-files.json").read_bytes())
files = plan["regression"] + plan["focus"] + ["tests/rsi/test_salience_policy.py"]
subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-rs", "-p", "no:cacheprovider", *files],
               check=True)
~~~

## Scope of the synthetic replay

A separate temporary copy with no article archive and no desktop model path was given artificial coefficient arrays for 300 journals. The simulated provider intentionally returned an invalid program and three timeouts. After identical-prompt sharing, 191 simulated requests filled 420 logical positions. The independent scalar calculation verified 840 history entries and 1,974 numerical differences from 329 votes. It checked another 546 zero placeholders. The test exercised registration, the five-generation ledger, campaign sealing and replay. The budget and intervention tests also compare journal counts, the actual versus reported error state, ambiguous requests, matched decisions and confidence interval calculations.

These figures describe controlled software tests. They supply no estimates of model quality, actual service consumption, biological efficacy or improvement across real generations.

## Real campaign and independent panels

The added test of the historical venue strata brought the study suite to 62 passing tests each on Windows and Linux. The registration bound 69 files. Both environments replayed the same 256 actual requests and reconstructed both sets of 82 inner and 16 outer comparisons using 60,000 bootstrap draws per family. All declared comparisons matched the recorded results. Earlier-fitting sensitivity reports matched across systems after normalizing line endings.

[The standard-library replay](check_transfer.py) separately recomputed 9,254 values from the anonymous data, including primary, lexical and descriptor-only trajectories, decision coverage, matched upgrade comparisons and the venue-stratum means. The largest absolute disagreement was below 4 × 10⁻¹³ basis points. This scalar check covers point estimates. The two numerical replays also recomputed confidence intervals using the same bootstrap implementation. A separate audit of the reported intervals checked the endpoint formulas, point estimates and cell counts.

For the assessment projections, [assessment.json](assessment.json) binds all four allowed matrices to the campaign. The scalar probability and block audit accepted one adjacent rounding choice at an exact halfway value in the first descriptor-only panel. No adjacent rounding exception was used in either primary panel. The [development audit](verification.json) accepted four such exact ties. The rounding rule was fixed before routing.
