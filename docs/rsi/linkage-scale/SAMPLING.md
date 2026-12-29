# Composition of the linkage cohort

This [accounting](sample_accounting.json) describes membership before
authoring or assessment. A record that passes the sampling rules provides
no evidence that feedback improves a decision. The sample is systematic,
with the periods and exclusions specified in the [collection plan](SAMPLE.md).
Courtesy of the U.S. National Library of Medicine. These historical records
may have changed. No endorsement is implied.

## Acquisition

All 165 scheduled parts contributed 30,000 records each. The [request
log](baseline_requests.jsonl) contains one transfer for each data file
and its own checksum file, 330 transfers in total. A storage check
stopped the process after the 100th complete part, before any request
for part 427. The [local interruption record](collection_pause.json)
captures the error, time and resume conditions. Its digest identifies
the log through the 500th event. That prefix and the unchanged schedule
were verified before resuming. The transfer log records 330 starts,
330 responses and 165 completed parts. No part was repeated.

## Where records left the sample

The first screen reduced 4,950,000 records to 576,160.
[The baseline summary](baseline.json) separates scope, language,
period, manual indexing and other exclusions. Of the remaining records,
277,159 belonged to the earlier period and 299,001 to the later period.
One record had ambiguous identifiers. For each other record the first
applicable exclusion determined its row.

| First applicable rule | Records |
| --- | ---: |
| Duplicate in the new schedule | 4,567 |
| Historical identifier or title inventory | 107,737 |
| Earlier citation or pilot material | 1,515 |
| First linkage sample | 978 |
| Author signature in an earlier citation set | 14,001 |
| Author signature in the first linkage selection | 228,260 |
| Admitted to journal grouping | 219,101 |

Totals for individual overlapping flags in [the allocation](panels.json)
cannot be added. Author signatures can merge different people and
can miss changes in names. The exclusion therefore concerns matching signatures.

## Independence and calendar

The admitted records comprised 119,108 earlier records and 99,993
later records in 4,474 journal components. Eligibility before
signature checks required 24 articles. A total of 960 earlier and
1,088 later components reached that count. They shared 700 components,
leaving 1,348 candidates. Of these, 284 could not supply disjoint
panels and 244 were unused. The 820 selected components contributed
19,680 distinct articles and 81,275 distinct author signatures.
A second construction returned the same allocation digest.

There were 500 early and 320 late components. The early allocation
included 20 fitting components followed by five waves of 16 feedback
and 80 assessment components. Only the first four waves can be used
to evaluate whether there are enough distinct errors. The late
allocation reserves 24 components for adaptation and 296 for
evaluation. The [decision plan](DECISIONS.md) controls all openings.

The components do not recur across roles within this experiment.
They do recur across studies. The previous linkage frame covered 499
of the 500 early components and all 320 late components. Of these,
239 early and 154 late components also appeared in the previous
selection. Since only 24 late components are for adaptation, at least
130 and at most 154 of the 296 evaluation components appeared in
that selection. Every evaluation component appeared in the previous
frame. A comparison within the evaluation sample can address transfer
to different records under the stated exclusions. It cannot establish
generalization to entirely new journals.

For 624 of 820 components, the final year of the first panel was also
the first year of the second. The remaining 196 had a strict calendar
separation. The aggregate counts bound the number of tied boundaries
in the target group between 100 and 296. They do not identify the
individual groups. These historical labels do not establish which
subject headings were available at publication.

## Verification

Run `python -B -E -S scale_flow.py --check` in this directory to
verify the prefix, reconcile each flow and calculate bounds from public
aggregates. For a flag present in p of m components, the count in any
n retained components is between max(0, p + n - m) and min(p, n).
The [synthetic checks](test_scale_flow.py) exhaust small subsets to
verify these limits. Private reconstruction uses the authenticated
projections separately. Neither operation evaluates utility.
