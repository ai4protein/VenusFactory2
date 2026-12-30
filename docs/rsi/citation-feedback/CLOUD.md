# Second source for the format check

The European XML pilot started with three HTTP 500 errors and six
completed XML responses in about two minutes. The first pilot continues
under its original lock. Do not resubmit any of those articles to another
service. To assess the feasibility of a larger series, test the
[PMC Cloud Service](https://pmc.ncbi.nlm.nih.gov/tools/pmcaws/) and the
[Open Data article layout](https://pmc-oa-opendata.s3.amazonaws.com/README.txt)
on **different articles** from 32 of the same 64 excluded journals.
There has been no access or rate denial in the first pilot.

Select the next article using a new deterministic hash order within the
same period in the first 16 journals of each pilot half. No pilot journal
can be reused for the later investigation. This second sample does not
measure agreement on the same documents.

Use HTTPS on the public, unsigned endpoint and request only the .1 XML
object. A .1 object may not exist. A higher version need not be preferred.
Do not enumerate other versions or replace missing records. All identities,
publication years, article-level permissions and extraction criteria must
pass the original checks. Use the original spacing, response size, refusal
and retry limits. Record every attempt. Do not write XML or score a model.

The cloud source is eligible for use on **new** articles only if at least
28 of 32 responses contain nonempty XML-sized bodies, at least 16 pass
the parser, both periods have at least one paper with eight or more valid
contexts, and no halt occurs. The choice of source will be fixed before
further collection. Do not mix source services or fill failed slots from
another service.
