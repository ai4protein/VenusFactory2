# Will a reviewer learned on one index travel to another?

In the [Europe PMC experiment](../evidence-availability/QUESTION.md) the writer
edits its procedure after observing how often an article with indexed full
text has a supplement. Its second task concerns another field in the same
database. Both flags can depend on the same indexing practices.

We add a test on Crossref, with new article and journal assignments and a
separate reference fit. The question for a bibliographer is how many citations
from a new journal carry a link marked for text mining. Such a link is a field
to check when planning a review. The [Crossref documentation](https://www.crossref.org/documentation/retrieve-metadata/text-and-data-mining/)
explains why its presence does not guarantee access. A negative record can
still have full text elsewhere. We will neither open a deposited link nor
infer permission to use it.

## Outcome and boundary

For each deposited journal article, forecast whether Crossref returns at least
one element of `link` with a nonempty HTTP or HTTPS URL with a host and
`intended-application` exactly `text-mining`. A missing or empty list counts
as zero. The [article query](https://www.crossref.org/documentation/retrieve-metadata/rest-api/tips-for-using-the-crossref-rest-api/)
is restricted to published dates in 2026, after the 2023–2025 selection
window of the two earlier assessments. We require the word *protein* or
*proteins* in the cleaned title. The flag describes a snapshot. Deposits
and publication dates can change. No comparison involves a biological effect.

We define this extension after receiving the first generation and initiating
the second generation, before scoring any of the three assessments. Freeze
the [existing five-generation experiment](../evidence-availability/COMPARISONS.md)
unchanged. Use every arm and all 12 writing histories, including failed
proposals according to the original rules. Additional writing budget is zero.
Crossref material must never enter editing or model prompts. A transfer
claim about this database requires a complete original experiment. This
extension cannot repair a failed primary comparison.

## Feasibility before sampling

Use the anonymous [public API](https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/),
with one request at a time. First request the count and the types of the
selected fields for one item each in January, June and December 2026.
Reserve the three items and every alias for exclusion. Report only the
count and metadata schema, with request and response hashes and UTC times.
Keep full receipts outside the repository. Do not tally outcomes at this
stage. Even a single observation of a field type can reveal field presence,
which is why these works will be excluded.

Leave at least ten seconds after a completed call before any new request.
Use a maximum of two retries for transient problems after 60 and 180
seconds, subject to any longer wait required by the server. Stop on access
restrictions, a redirect, incomplete receipts, response validation failure or
exhausted attempts. Bound the next stage and freeze exclusions, allocation,
transfer scores and uncertainty before collecting the main sample. If the
minimum number of new journals is unavailable, report the shortfall.
