# Can a large screening archive support a test of self-improvement?

The available records do not support the proposed equal-quota evaluation
at the target effect under the planning scenarios. Among 28,216 papers
reserved for evaluation, only 123 journal groups could supply eight
papers in each of three chronologically distinct stages. For a difference
of 0.02 relevant papers per two terminal reads, a sparse model of gains
would require 511 independent groups. This gap persisted when we
increased the number of papers per journal.

The [sampling plan](PLAN.md) asks whether experience changes how a
learner improves an identical starting predictor. A useful experiment
would compare updates learned from correctly paired decisions with
updates from reassigned histories, ordinary supervised updating and
earlier checkpoints. Comparing the predictions of two already trained
rankers would answer a different question. This study measured the
availability of comparison units before using any judgments. We made
no model requests, spent no experimental model tokens and estimated
no learning or transfer effects.

## Which articles were available?

Seymour, Damle, Sette and colleagues described 89,884 manually screened
abstracts in [BMC Bioinformatics 12, 482 (2011)](https://doi.org/10.1186/1471-2105-12-482).
The [archived fourth supplement](https://pmc-oa-opendata.s3.amazonaws.com/PMC3314711.1/1471-2105-12-482-S4.XLS)
from [PMC3314711](https://pmc.ncbi.nlm.nih.gov/articles/PMC3314711/)
is part of the authors' cross-validation material. A spreadsheet reader
found 65,535 distinct valid identifiers. A second check counted occupied
first-column cells directly in the workbook records. It found one
worksheet with 65,536 rows including a header and no gaps. Both checks
used the same container library. The file is 24,349 records short of
the published description. The publisher endpoint returned HTTP 503
on a metadata request and a file request. Whether the copies agree,
which records are missing and how their omission relates to judgments
remain unknown. We did not use other supplements as replacements.

The [identifier projection](roster.py) uses only the article number.
The file contains judgments and the spreadsheet library may decode cells
in memory. No decision label, row position or worksheet name determined
a split. The groups reflect the recoverable records. The original class
proportions cannot be assumed for this subset.

| Earlier document source | Source IDs | Matches by ID |
|---|---:|---:|
| BioCreative III ACT | 12,280 | 7 |
| BioCreative II IAS | 6,172 | 121 |
| BioCreative VI triage | 5,509 | 42 |
| DrugProt training | 3,500 | 4 |
| Union | 26,864 | 170 |

Some earlier sources share identifiers. Their 174 matches represent 170
distinct exclusions. The [historical sources](../reading-edits/SAMPLING.md)
cover the named releases only. Several [older inventories](../judgment-support/README.md)
are documented in aggregate. Whole-set checksums cannot establish individual
membership. Absence of overlap with the four releases does not establish
novelty across the project or absence from model training.

We queried [Europe PMC](https://www.ebi.ac.uk/europepmc/webservices/rest/)
for 65,365 remaining identifiers. Of 236 metadata attempts, 18 returned
HTTP 503. All 218 batches eventually succeeded. Four articles were absent
from complete responses. The nine received files in the accounting table
are the workbook and eight historical downloads in the first pass,
separate from the metadata requests. A [second reconstruction](recheck.py)
retrieved those same nine pinned files and checked the assignment against
the blinded metadata from the first pass. It did not requery the live
index. See the [first log](retrieval.jsonl), [second log](independent.jsonl)
and [verification report](verified.json).

Among 65,361 returned records there were no additional prior title
matches. We excluded all 53 records sharing a normalized title.
Ten records shared a nonempty DOI with another paper. Six had already
been excluded by title, leaving four more exclusions. Of the 65,304
papers retained, 4,666 lacked a DOI. A missing DOI cannot identify a
duplicate. The [flow](flow.json) and [anonymous year counts](groups.json)
contain no individual article identifiers or text.

## How many journals can supply three stages?

A digest of the normalized journal name assigns one role to the entire
group. Known identifiers, normalized titles, nonempty DOIs and journal
keys are disjoint across roles. A name change can split a journal and a
shared name can merge several. Distinct keys are not evidence of
statistical independence. Calendar order uses publication years, which
do not establish when curators made their decisions.

| Intended role | Papers | Journal keys | Largest group | At least 24 papers | At least eight in each of three ordered periods |
|---|---:|---:|---:|---:|---:|
| Fit document predictors | 8,670 | 482 | 1,122 | 65 | 58 |
| Develop the updater | 12,391 | 507 | 1,673 | 70 | 63 |
| Calibrate feasibility | 16,027 | 485 | 5,718 | 64 | 61 |
| Evaluate | 28,216 | 977 | 2,102 | 138 | 123 |

The largest journal group accounts for 35.7% of calibration papers.
Repeated decisions on those papers cannot supply independent journals.
The strict allocation requires three consecutive periods with no shared
years, each large enough for its entire quota. Two implementations
agreed, one completing each stage as early as possible and the other
enumerating every pair of year boundaries. The assignments were not
rebalanced after counting.

## What gains could the proposed evaluation distinguish?

An episode allocates eight articles each to feedback, checking and
terminal application. Each procedure selects two terminal articles once.
The endpoint is the difference in hits per pair, averaged over K episodes
in each journal and then over journals. For a single realized score,
K times the journal difference D is an integer. If the population mean
is d = 0.02, the variance cannot fall below d/K minus d squared for the
four quotas. This follows because every integer L satisfies L(L-1) >= 0.
The [resolution analysis](RESOLUTION.md) was added during collection,
before inspecting group counts. A continuous endpoint or repeated
stochastic averaging would need a separate calculation.

| Papers per journal | By count | By year | Minimum SD | Gaussian scenario, journals | Sparse example, journals | Sparse probability with year order |
|---:|---:|---:|---:|---:|---:|---:|
| 24 | 138 | 123 | 0.1400 | 547 | 511 | 0.35% |
| 48 | 79 | 75 | 0.0980 | 268 | 255 | 1.02% |
| 96 | 46 | 46 | 0.0678 | 129 | 127 | 2.82% |
| 192 | 25 | 25 | 0.0458 | 59 | 63 | 3.61% |

The [Gaussian scenarios](capacity.json) target 80% marginal power,
using a two-sided family error rate of 5% across four Bonferroni-adjusted
contrasts. At one episode, for example, assuming an SD of 0.04 would give
45 journals. That variance is incompatible with the proposed discrete
count at the target mean. Substituting the smallest compatible SD gives
547 journals under the same approximation.

The [sparse example](resolution.json) assumes independent journals,
each either tying or gaining exactly one net hit with probability K/50
for a gain. A two-sided sign-flip test requires at least eight such
wins. Its validity under a null requires invariance to the paired
swaps. The design probabilities are specific to the stated distribution
and test. Neither calculation estimates actual power on these articles
or sets a universal bound.

### Could a different equal quota fix this?

After the primary calculation we [considered every equal quota](QUOTAS.md)
supported by the evaluation groups. With year order the largest number
of episodes was 272, from 17 journals with 16 episodes each. This also
gave the largest probability of reaching the sparse threshold, 14.26%.
With no time ordering the maxima were 285 episodes and 18.20%, from
19 journals with 15 episodes each. Beyond 50 episodes per journal the
one-win example is undefined, but fewer than eight journals qualified
even without time ordering. See the [full enumeration](quotas.json).

For these reasons we would not open the reserved outcomes for the
equal-quota experiment. A follow-up needs independent replication or a
separately justified design using more information per journal. It must
still distinguish better updating from better starting predictions,
charge for exploration, and demonstrate that mistakes in acceptance,
refusal and rollback can actually be observed.

## Reproduction and attribution

The derived data summarize the fourth supplement of Seymour et al.
([CC BY 2.0](https://creativecommons.org/licenses/by/2.0/)), filtered
and grouped as described above. The historical document sources are
identified in the [source manifest](../curation-choice/sources.json)
and [prior inventory](../reading-edits/inventory.py). This release
contains aggregated metadata and request accounting, not the workbooks,
raw documents or labels.

Preserve the paths in [bundle.txt](bundle.txt). With Python 3.12 or
later, the following commands from this directory require no network
or model credentials. The third command uses the original
[xlrd 2.0.2 wheel](https://pypi.org/project/xlrd/2.0.2/#files)
checked against its SHA-256 in [supplement.py](supplement.py).
The portable package includes the wheel with its license. In a source
checkout supply the path to the same wheel as the first argument.

```text
python -B -E -S -W error replay.py
python -B -E -S -W error quotas.py
python -B -E -S -W error check.py ../../../dependencies/xlrd-2.0.2-py2.py3-none-any.whl test
```

The [original manifest](primary.lock) at b703857 and the
[extended manifest](audit.lock) differ only by the quota analysis,
its tests and its numerical output. The first command checks the
extended manifest and recalculates capacities and planning scenarios.
The second verifies the post hoc enumeration. Their final lines are
`431a2eccba071e0827421aa736ce6a09488b8685e511881c6581a3f047025010`
and `f98ef5b46b5b971600bda6ca7a370277d756e4600cfedc8ae4cf51f91fd1c0fa`.
The offline calculations cannot reconstruct individual membership from
anonymous counts alone. Live bibliographic records can change.

For an independent intake, use a new copy of the methods with the
pinned [roster](roster.json) and a new empty working directory for
temporary metadata. The [collector](collect.py) takes the wheel path
and that directory, and writes new flow, journal and log files alongside
the methods. Start with no generated flow, groups or retrieval log there.
Run [recheck.py](recheck.py) with the same arguments in that copy, then
run capacity.py and resolution.py each with the --create option where
their result files do not yet exist. Preserve the original outputs for
comparison. Source retrieval is separate from offline verification.

A direct unit-test discovery attempt lacked the workbook dependency.
The pinned test runner resolves that failure. The publisher's HTTP error
also produced an unclosed-response warning. The error path now closes
the response. Both publisher attempts failed, and the archive discrepancy
remains unresolved.
