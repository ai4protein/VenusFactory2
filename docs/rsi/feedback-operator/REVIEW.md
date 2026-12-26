# Assessment of evidence for self-improvement

## Review before external scoring

A separate automated reviewer inspected the primary specification and the learning and scoring code without reading the study outcomes. A second pass examined the randomized companion protocol. These were internal implementation reviews. They do not replace external scientific review.

### What is learned?

The model selects six integers for each of three decision branches. The resulting algorithm estimates whether an alternative action improves screening from examples of past consequences. Its parameters can change across generations. The supervisor that admits a new algorithm after the first batch and retains it after the second has fixed thresholds. The third batch cannot influence retention in the same generation. The agent can modify a decision rule in the experimental environment. Neither the model weights nor the production gate are updated.

The first-generation rule is installed without screening. Later rules are selected. Improved terminal performance could arise from repeated search followed by selection even if the model's ability to propose improvements is unchanged. The always-install replay reuses proposals generated under the observed retention history. It cannot recover the proposals that would have arisen under a different history.

### What does each intervention identify?

The primary information control reassigns consequences during external fitting. All alternatives share delivered rules, examples and exposure to the development history. It tests transfer of a procedure for using feedback. A growing difference from reassigned outcomes can also occur when performance with reassigned outcomes deteriorates. Both loss series must be shown.

The randomized comparison varies the association between historical contexts and consequences in the prompt. Each of 60 nonoverlapping packets is presented in three forms with the same parent. The assignments change thread submission order within a wave. Server-side processing order and independence of concurrent calls are unverified. Contention or shared limits could influence the swap test. The unlinked format can be recognized and its length differs. Permuted bundles can remain in place or contain identical values. A difference driven by delivery rates is evidence about the full request process. Its interpretation as a change in the quality of delivered rules requires additional support.

The two comparisons use the same adaptation records and assessment documents. The randomized proposals have no descendants. The companion comparison cannot establish improvement over generations or serve as an independent replication of the primary test.

### Units and uncertainty

The loss denominator includes every original decision opportunity. Credits are differences in the number of papers carrying a topic among the first ten. The two possible exposure periods account for the factor of two in the conversion to percentage points. Counts of changes pooled over paths represent repeated decisions on the same opportunities. Availability of both positive and negative examples in a branch does not establish that a learned table has enough examples for every cell.

The 12 paths share development material and the external fitting sample. The randomized comparison aggregates the five packets from each parent before estimating between-parent dispersion. The marginal standard errors and intervals are conditional approximations. Topic queries, ranker pairs and random reassignments do not independently replicate a study. Coverage of the historical exclusion lists is finite. A missing publication tag is not an expert judgment of irrelevance.

Static inspection identified no use of later evidence at the initial decision, no use of C to retain an update, and no discrepancy in the signs, cost conversion, assignment counts or stated multiple-comparison rules. Numerical checks reimplement the scoring formulas. They share the episode builder and cannot exclude errors in that common construction. The [descriptive diagnostic](GATE.md) was added after the development outcomes became available.

## Scope of the transfer assessment

The [second assessment](replication/PROTOCOL.md) changes the publication corpus, target definition and pool size. Each group contains two sets of 75 papers, each supporting the same five tasks. The 80 decisions are dependent within the 150-paper group. The smaller pool means the proportion of papers examined differs between assessments. The direction and magnitude of comparisons within the new assessment are more informative than a difference between absolute losses across the two corpora.

The sources share a curation framework. The six source categories are explicitly represented in the pooled training data. Source-specific results and deletion checks explore sensitivity. They do not simulate performance on a new curation service with no local fitting data. Identifier and title audits address document reuse. They cannot establish independence of subject matter or exclude prior exposure during language model training.

## Manuscript comparison

The draft entitled *Evaluating recursive self-improvement in a scientific agent for protein research* was checked read-only. The main source, line 9, summarizes both program reuse and policy adaptation. Lines 17–24 distinguish the questions. Lines 71–106 report search and reversal results. Lines 145–152 specify the policy tests. Supplementary Note S10, particularly line 431, requires strictly positive adjusted lower limits and nonzero interval widths. The code availability statement at lines 158–163 cites an earlier revision. The article and supplement checked here had SHA-256 digests `d36f992dff8a3cfa0dc3477443cd1e128b91160133d1980c63abf9044050ccd5` and `e0566600750751b0a1b621daf23eed49659c86ccf09e70b7fd7ebe39953813b9`, respectively. These identify local source files, without attesting to a version on a document hosting service.

An independent automated reader of both sources reached the same distinction between the offline policy comparison and a claim about Scientist's capacity to improve its own search. The abstract should identify the two study designs separately. The manuscript's conclusion about the absence of sustained gains in the original comparison remains consistent with its reported uncertainty. The data here must not be substituted into the earlier study's endpoints or presented as a rerun of that experiment.

In the new tests the transferable object is a bounded procedure for fitting a decision table. The additional [upgrade comparison](supervision/PROTOCOL.md) applies that same object to real proposals for its own lineage. It measures how well each checkpoint can choose from the same options. It leaves the downstream effects on future searches unidentified. The [adjacent-gain analysis](durability/PROTOCOL.md) adds the manuscript's requirements concerning the four successive changes, final improvement and a no-withdrawal comparison. It is stricter than an endpoint comparison on its own.

The experimental setting remains narrow in three ways. Exposure to correct feedback at proposal time was randomized only after the first generation. Persistent changes to a proposal generator would require moving the generator across checkpoints with an identical parent, fresh tasks and a common feedback budget. An intervention replacing the supervisor throughout whole lineages would test downstream effects of its decisions. Finally, retrieval of published tags has no measured protein engineering endpoint. An independent assessment of scientific relevance would require blinded human judgments or a separate non-interventional research benchmark with a verified substantive outcome.

## Review after opening the assessments

Separate automated readers reconstructed the twelve adaptation contrasts and four proposal comparisons on each corpus from archived losses. They checked the permutation comparisons, the proposal swap tests, deletion sensitivity and loss units. The evidence-code assessment had the same sign for all 16 estimates after deleting each source from the test groups in turn. Every source still contributed to fitting. This calculation cannot simulate a new curator.

A separate calculation from the parent and candidate costs recovered all 570,240 topic decisions and 349,920 evidence-code decisions across the repeated checkpoints and controls. All 26 supervisor contrasts and the ordered integer totals for their 24,000 paired resamples per contrast agreed. The [branch diagnostic](supervision/activation.md) was performed after opening the assessments. A reviewer independently checked the action changes. Counts of eligible cases, rows with a positive training mean and cases where a switch would have been profitable in hindsight answer different questions. The test did contain opportunities to correct both a prior acceptance and a prior withdrawal.

These checks use the same archived measurements. They do not represent new model runs, an independent retrieval of the original snapshots, or adjudication by a subject expert. The strong interpretation that Scientist continually improves its own upgrade decisions fails the prespecified tests. The narrower finding that matching contexts to consequences improves a fitted ranking rule relative to a within-action permutation does survive both bibliographic assessments.
