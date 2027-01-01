# Two inventories had the same field name

The first attempt to [apply the sampling rules](INTAKE.md) stopped in `inventory` with `ValueError: Duplicate source`. A later intake had a set named `additional`. The much older catalogue reader also returned a set named `additional`. The check ran before the dictionary merge. No source was overwritten. The study had no assignment or version comparison when we identified the problem.

The failed [code revision](https://github.com/ai4protein/VenusFactory2/tree/dbc19abd54f2eaa6f5ad9c64538b3581febe68ab/docs/rsi/citation-refresh) and its [original lock](intake.lock) identify the attempt. The exit code was 1. The local log has SHA-256 `437ee3d2aaacfa8e90ed758d50a694f649879e5bd113d12a4c2faeb363fc1fe0`. No model was called.

The [previous reader](../return-evidence/screen_records.py) already gives the later intake the public label `additional_intake`. Use its five public labels, check the correspondence with the stored fields and keep the separate `additional` entry from the earlier catalogue. The [regression tests](test_inventory.py) check both exclusive hits, a joint hit, a missing source and an unknown collision. The repaired implementation writes [a new lock](intake_names.lock). The eligibility checks, input files and thresholds are unchanged.
