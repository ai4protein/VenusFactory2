# Can an installed program improve the choice of its successor?

A four-round trajectory ends before a newly installed fourth program
can decide on a fifth proposal. This follow-up examines the next
decision in a separate sample of bibliographic citation tasks. It does
not add a round to the [earlier test](../citation-feedback/ANALYSIS.md).
No outcome of that test may influence sampling. It remains possible
for a proposed program to be effective when evaluated on common
decisions but seldom gain the authority to make one.

## Screening a different population

Use the [Europe PMC search fields](https://dev.europepmc.org/doc/EBI_Europe_PMC_Web_Service_Reference.pdf#page=56)
for a separate abstract search. Restrict to English MED records
with CC BY open access and indexed full text. Require protein or
proteins in the abstract. Exclude the entire title query from the
[earlier inventory](../citation-feedback/inventory.py). The field match
defines a bibliographic sampling frame. It cannot establish how central
proteins were to any particular paper.

Count each annual set from 2018 to 2024, inclusive, by first
publication date. Do not treat annual counts as independent observations.
Run the [count script](handoff_population.py) with a single
[reader](../citation-feedback/transport.py), spacing starts by at least
0.65 seconds. Use a single-record page and read the total only. Retain
the full request ledger including interrupted requests. A permission
or rate denial stops collection. There are at most three attempts per
request. The only public outputs at this stage are non-identifying
receipts, counts and code.

The old 2025 stability screen, 2026 abstract and return studies and
2015 to 2017 table study preclude an exhaustive identity check. A
feasibility count on the previous index found 687 candidate records
from 2025 outside its scheduled and pilot journals, with two distinct
dates in 119 journals. That count addresses only the recent journal
filter and recoverable historical identities. Neither those articles
nor the 2016 and 2017 records enter this experiment.

Before obtaining any full text, specify a separate metadata protocol,
exclude all available historical identities, reconcile journal
components across both frames and fix an article schedule. Require
disjoint citing articles and terminal queries. Distinguish journals
seen in extraction from journals used for analysis. Under no condition
can known overlap with an earlier experimental journal enter an
independent-journal estimate. Publication years and historical
exclusions follow [the original limits](../citation-feedback/COVERAGE.md).
A separate protocol must precede author requests and decision scoring.
No task code changes a running service.
