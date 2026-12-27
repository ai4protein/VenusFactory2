# Could publication language provide a separate transfer experiment?

This independent feasibility question concerns a change of publication environment, beyond the [English inventory](ERA.md). It cannot repair a failed inventory or replace any previous test. Never combine the two samples. It is limited to three distinct count requests after closing the 1980s metadata collection. No identifiers, articles, outcome flags, candidate forecasts or study assignments enter this phase.

## Fixed population and stopping bound

Use [NLM publication date, title and publication language fields](https://pubmed.ncbi.nlm.nih.gov/help/) with ESearch and retmax zero. Use the following three periods, in order. The first two are equal length intervals before 2020. The third is their union.

~~~text
1980:1999
2000:2019
1980:2019
~~~

Substitute the period into this query.

~~~text
(("protein"[Title] OR "proteins"[Title]) AND {period}[dp] AND medline[sb]) NOT english[la]
~~~

Search dates may include more than one date of publication. From the sum of the two period counts subtract the union to estimate the overlap. Remove that overlap from both periods. A negative overlap, an impossible union or a failure to reconcile the requests stops the analysis. Counts are a dated snapshot. Terms have the meanings given by the service. Use a single sequential client with at least 0.8 seconds between attempts, preserve all retries and never relax a filter. No private information goes to the service. Respect the [NLM terms](https://www.nlm.nih.gov/databases/download/terms_and_conditions.html). No endorsement by NLM is implied.

Use the [earlier successor decision planning scenario](PRECISION.md) as a scale check. Within each period require the possibility of 161 separate groups of three source and three target journals each with 24 papers, and a further 2,500 training papers from other journals. This implies at least 25,684 papers after removing cross-period duplicates in each period. This is an optimistic screen for one endpoint. It makes no power claim for the subject, joint decision criteria, or inner journal decisions.

If either bound fails, stop without querying any identifiers. If both pass, first register a distinct, outcome-blind check for publication and journal identity, language and date support. Require explicit non-English language without English among the languages, and explicit manual indexing. Exclude all known articles, versions, duplicate titles and DOI values, prior development, training, assessment and surveyed journals, including failures and the preceding English inventory. Keep sources and targets disjoint by journal across periods and exclude unresolved journal identities. Verify that language and era can be separated before attributing a difference to either. No count permits access to an outcome.

The [NLM description of translated titles](https://www.nlm.nih.gov/pubs/techbull/so15/so15_non_english_language_titles_pubmed.html) explains why a title match may involve a translation. The population concerns publication language. It cannot establish comprehension in the original language. Both periods share an indexing service and may differ in terminology and publication practices.
