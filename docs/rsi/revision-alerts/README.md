# When should a literature service revisit a preprint?

Both intakes stopped before any model calls. The first failed a check on
record identity. In the second, excluding papers seen by earlier studies
removed every observed revision in the development windows. Start with
[the counts and explanation](RESULTS.md) or the [first intake](FIRST.md).

## Study design

- [Sampling](SAMPLING.md) and [allocation](PRIOR.md) define the two new
  subject feeds, all earlier contacts and the dates assigned to each role.
- [Admission](ADMISSION.md) fixes the minimum information needed to
  compare decisions. The [recorded decision](admission.json) ends this
  study before fitting any reference models.
- The planned [feedback conditions](WRITING.md) and [comparisons](HYPOTHESES.md)
  separate updating a forecast from judging a proposed change.
  [Replay](EVALUATION.md), [feasibility bounds](POSSIBLE.md),
  [uncertainty](STATISTICS.md) and [shorter histories](observations/METHOD.md)
  describe analyses that were never performed on the study targets.

## Checks from a clean checkout

Run the [public audit](../../../scripts/rsi/evaluation/audit_alerts.py)
from the repository root. It uses the Python standard library and reads
only public files. The release tests also check that inconsistent
records and unexpected prediction material cause a failure.

```bash
python -B -S scripts/rsi/evaluation/audit_alerts.py --json
python -B -S tests/rsi/test_review_revision_release.py
```

The following commands use invented inputs and require NumPy. The first
checks the procedures in a temporary copy. The second includes a larger
replay of synthetic forecasts. Neither issues a request to a model.
Synthetic cases contribute no evidence about the research questions.

```bash
python -B docs/rsi/revision-alerts/check_examples.py
python -B docs/rsi/revision-alerts/check_examples.py --replay 2
```

## Development source check

The [post hoc reader](development_trace.py) requires the original dated
page projections, the private contact index, the teaching partition and
the exact [historical version file](../citation-refresh/source.json).
A fresh query can return different records. With absolute paths to these
archives, run the following command.

```bash
python -I -B -S docs/rsi/revision-alerts/development_trace.py "$INTAKE_ARCHIVE" "$VERSION_CSV"
```

This prints the canonical [development table](development_trace.json).
It limits page access to the molecular biology feed through June 2022
and uses the first half of 2020 and the four quarters of 2021 as entry
windows. It denies access to the later target and support partitions.
It checks each counted teaching outcome against the independent calendar
calculation. The primary DOI comparison bypasses the historical title
and publication aliases. In `primary.by_membership`, rows indicate
absence and presence in the version file, respectively. Columns indicate
absence and presence of the 180-day event. The cells sum to 1,093 papers.

The private files contain article-level identifiers or derived keys.
The public record includes [partition digests](partitions.json) and
aggregate counts. It cannot recover individual paper assignments.
