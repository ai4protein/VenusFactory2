# Development checks requiring a correction

The failures below occurred in synthetic tests. They do not count as model responses. Physical failures during the actual experiment are preserved with their original identifiers in [calls](calls) and linked to every affected comparison in [decisions.json](decisions.json).

| Check | First observation | Correction |
| --- | --- | --- |
| `test_nonzero_search_step_costs_reconcile` | The synthetic history selected step zero throughout. The assertion requiring a nonzero step failed. The first batch reported 46 passes and one failure. | Adjusted the artificial inputs to exercise a nonzero calibration step. The rerun passed all 47 checks. |
| `test_original_bank_used_once_and_unchanged_in_both_conditions` | Four tests passed. The assertion that the shift in the state comparison was nonzero failed with `0.0 == 0`. Opposing gains cancelled in the artificial alternating columns after pairing. | Constructed known gains of 1,000 basis points for each of two periods in the affected synthetic comparison. Checked the shift against 10/6 percentage points. All five delivery tests passed. |

The first failure has a saved console log. The second is recorded here from the test operator's report. The original console stream was not retained. Neither correction changed the study data, policy, assignment, scoring rule or success criterion.
