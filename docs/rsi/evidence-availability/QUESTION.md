# Learning to decide which revisions to keep on a new evidence source

A reviewer importing citations from a local bibliography may need to estimate how many records can support a full-text check and how many full texts have associated supplements. A journal's coverage can differ substantially from the mean across journals. The first few lookups in a new journal let us test a forecasting procedure and judge a proposed change to it. We ask whether procedures written after earlier mistakes can make better use of the same four lookups.

## Two tasks

Use the MED collection of [Europe PMC](https://www.ebi.ac.uk/training/online/courses/embl-ebi-programmatically/europe-pmc-programmatically/). The [API examples](https://www.ebi.ac.uk/training/online/courses/embl-ebi-programmatically/wp-content/uploads/sites/128/2020/11/Webinar-slides-Europe-PMC-programmatically_2020.pdf#page=28) illustrate the metadata fields. Follow the field definitions in the [service reference](https://staging.europepmc.org/doc/EBI_Europe_PMC_Web_Service_Reference.pdf#page=29).

* For **supplements**, given a journal article flagged as having full text in Europe PMC, predict whether the same source flags supplementary material (`hasSuppl`). This is the task that will supply feedback for writing.
* For **text**, given a separate set of journal citations, predict whether Europe PMC flags full text (`inEPMC`). Assignment to this task must precede any use of the full-text flag for eligibility. No result on this task may enter the editing feedback.

Both outcomes are binary properties of a metadata snapshot. They say nothing about the quality of a supplement or completeness of the available evidence. A negative flag cannot exclude access elsewhere. If all lookups are available, the service gives the flags directly. This is a retrospective experiment on adapting a forecast with a limited number of lookups. We make no claim to forecast future deposits or improve on a direct lookup.

The [preprint revision study](../citation-refresh/SAMPLE.md) stopped before grading. Its 1,213 retained works remain unused. It concerned changes within a deposit. This study concerns coverage across distinct journal articles and uses neither the version comparison nor its calendar. Exclude the full preprint intake from this study, in addition to previously screened citations. A [previous indexing study](../return-evidence/RESULTS.md) found little information in a two-word check. Here every completed lookup gives the squared probability error of all available alternatives. A change can transfer both the forecasting procedure and control of the next review.

## Initial inventory

Use calendar years 2023, 2024 and 2025 by the index's recorded first publication date. Limit the search to the journal article publication type. Use the words protein or proteins in the title, and retain the exact token check when screening. This concentrates the evaluation on recent protein literature without relying on a word that appears only in an abstract. The previous [calendar review](../return-evidence/SAMPLE.md) showed substantial variation in prior overlap across years. The unit of transfer will be a journal group, with disjoint groups for fitting, teaching and each assessment.

Start with counts and a schema check. Query only the public bibliographic index. Inspect field names and types on a single result per year without recording values in any public file or computing frequencies of the outcomes. Reserve these three identifiers for exclusion. Record every request and failure. Choose the batch sizes, membership checks, minimum number of groups, historical comparisons and allocation order before retrieving the study records. No new program may be requested until a separate test on earlier material establishes opportunities for missed improvements, harmful installations and harmful reversals. Do not filter review groups by their observed decision quality.
