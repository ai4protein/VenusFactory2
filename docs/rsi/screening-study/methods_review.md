# Independent agent review of the screening study design

An AI agent prepared this methods review. It has no external peer-review status. The assessment draws on the [protocol](PROTOCOL.md), the source files linked below and the local request wrapper. The reviewer did not inspect rankings, trial records, responses, evaluation outputs or performance summaries. All observations concern the design. Neither successful execution nor protocol adherence has been established by this review.

## Editorial assessment

The design supports a retrospective question. Given one known inclusion and a labelled pilot set, does access to previous trials improve the choice of a second screening batch in other review families? A separate experiment can evaluate whether a proposed rule chooses well between two fixed rankers. Both questions are relevant to interactive retrieval.

A stronger claim about recursive improvement requires evidence that a learned rule changes subsequent learning for the better. The present design leaves the effect of the rule entangled with changes in candidate generation, information and the distribution of comparisons. Those limitations would preclude a claim of sustained autonomous improvement even if a final ranker outperformed its starting point.

## Principal threats to interpretation

### The final rule has no opportunity to affect the final ranking

In [the state transition](../../../src/agent/scientist/evidence_lab/screening.py#L138-L158), the previous rule evaluates the proposed ranker. The new rule becomes active for the next round regardless of whether the ranker was retained, rejected or rolled back. An invalid response preserves both states. Consequently, the G4 ranker reflects decisions through the G3 rule. The G4 rule can be tested on hypothetical comparisons but has no subsequent live decision in this experiment. A rollback restores the parent ranker while allowing the proposed rule to persist. The experiment cannot establish that the system detects and reverses harmful changes to its own admission rule.

The timing matters earlier as well. The first rule proposal is made before any trial feedback. The first rule informed by past errors can be proposed at G2 and used at G3. Report ranker and rule trajectories separately, with the version actually used for each decision. A new independent experiment should give the terminal rule subsequent decisions and evaluate the downstream trajectory after assigning the learned or reference rule to identical starting states.

### The symmetric admission benchmark measures a narrow form of discrimination

Consider a pair of rankers with third-family recall difference \(d\) and the reversed pair with difference \(-d\), using the same ordered family triple. Write \(a_+\) and \(a_-\) for the two binary admission decisions. Under the [specified regret](PROTOCOL.md), the sum of regrets is

\[
  |d|-(a_+-a_-)d.
\]

Always retaining and always replacing therefore have exactly the same average regret. Any rule taking the same action in both orientations contributes the same paired regret as those controls. A benefit requires directional discrimination. Two separate constant policies do not provide two independent standards of comparison. Action frequencies, harmful acceptance and missed gains remain informative and should be reported separately.

The test uses ordered pairs of seven predefined rankers. The trial process instead proposes conditional mixtures against an incumbent selected by previous decisions. The test also applies the gate and audit to one family each, whereas development uses averages over the families in a block. The resulting scale and uncertainty of a gain may differ substantially. Report this endpoint as transfer to a balanced set of primitive comparisons. To test operational admission, freeze a new collection of realistic incumbent–proposal pairs before viewing their outcomes, preserve natural proposal direction, match gate and audit sizes, and predefine the relative cost of harmful changes and missed gains.

### The contrasts identify packages of changes

The [prompt](../../../scripts/evidence_lab/screen_trials.py#L56-L88) supplies previous decisions, proposal parameters, gains and seven control gains together. A masked call retains the current ranker, previous rule, generation and chain identifier. These can convey prior decisions. Even proportional weight vectors can encode different histories while inducing identical rankings. A shared first draw improves pairing. Subsequent model calls receive different inputs and can generate different proposals.

| Contrast | Supported interpretation | Important unresolved alternative |
|---|---|---|
| Feedback versus masked | Incremental value of an explicit trial history given access to state | The longer input also contains control scores and parameter trajectories. Its effect cannot be attributed specifically to learning from errors. |
| Feedback versus fixed | Effect of allowing the rule to change along a complete path | A different admission changes the incumbent and later proposals. The prompt still asks the fixed arm to improve a rule it cannot install. |
| Retained versus proposed ranker | Consequence of retaining the parent at a particular step | Later proposals depend on that choice. This comparison does not estimate the effect of the entire admission policy. |
| G4 versus G0 | Change from quantized seed similarity to the retained policy | Access to supervised centroid and classifier scores can help even with no history or learned rule. |
| G4 versus the development-selected reference | Performance relative to one selected member of a limited library | The library omits conditional mixtures, matched parameter search and iterative screening methods. |

A stronger mechanism test would replay the same frozen proposals under every rule and separately randomize access to error indicators, numerical gains and control scores. Include a history of comparable length with a prespecified permutation of past feedback. Compare against a deterministic optimizer and random search with the same feasible programs, objective queries and proposal budget. A crossed design that holds the proposal generator fixed while changing admission, and conversely, would separate the effects on future learning.

## Population, information and costs

[Family construction](../../../scripts/evidence_lab/screen_partition.py#L54-L105) precedes eligibility filtering, and cross-family OpenAlex identifiers are removed without reallocating reviews. These are useful safeguards. Distinct work identifiers can still represent the same publication or study. The author key comes from the directory name, and the overlap cutoff does not establish topic separation. Describe the target as held-out families from one corpus. Before claiming domain transfer, check DOI and near-duplicate overlap, publish a non-textual overlap audit and repeat evaluation on an independently collected set of reviews.

[Selection and seeding](../../../scripts/evidence_lab/screen_corpus.py#L23-L117) require public availability, a cleaned abstract, sufficient final inclusions and one known positive. The same review is assessed from one deterministic seed. The estimand is conditional on these choices. Reviews with very sparse evidence or no available positive are outside its scope. The family mean gives equal weight to families, even when the numbers of reviews and eligible records differ. Distinguish missed review–record pairs from distinct missed articles when pools overlap within a family.

[Feature computation](../../../scripts/evidence_lab/screen_scores.py#L61-L127) uses document frequencies from the entire unlabelled pool and class statistics from the common prefix. The source inspected here provides no direct evidence that suffix labels enter the ranking features. A useful independent test would hold the seed and prefix fixed, permute only suffix labels and verify identical ranks and selected identifiers. Repeating seed selection after permutation would change the question.

The reading limit applies to one simulated retrieval policy. Computing family recall requires the total number of eligible inclusions, and shadow evaluations score multiple alternative selections using archived judgements. The union of articles needed to observe those counterfactual outcomes can exceed a single policy’s allowance. Moreover, the feedback uses final inclusion decisions that may require full-text review. Report ranker-specific reading counts, distinct records consulted across development alternatives, expert supervision requirements and model usage separately. Prospective workload savings require measured screening time, a seed acquisition procedure and realistic delays in adjudication.

## Inference and reproducibility

Six chains share the same development partition and test families. Reversing a pair, recombining a family triple or evaluating a new generation creates no additional independent family. The proposed crossed jackknife describes sensitivity to the observed chains and families. It omits uncertainty from regenerating development partitions, choosing alternative seeds and changing the underlying review corpus. Adding the two variance estimates does not by itself guarantee simultaneous coverage. Retain the planned descriptive interpretation and show the distribution of chain-level contrasts and family deletion ranges.

The late-minus-early contrast compares two two-step increments. A weak start can increase it mechanically, and bounded recall can compress late gains. Report each adjacent increment, remaining headroom, unchanged policies, ties and failed slots. State whether the criterion requires every adjacent increment to be positive. Acceleration is outside the six named simultaneous contrasts. Any confirmatory acceleration test needs its own prespecified error control and replication on fresh tasks. An improvement in feedback relative to controls over time would be more diagnostic than a rising trajectory alone.

The [dispatch manifest](../../../scripts/evidence_lab/screen_trials.py#L28-L49) binds the protocol, several source files and ranking hashes. It does not include a final inference implementation. Test labels are already present in the locally generated files. A hash commitment documents file identity and cannot establish chronology or exclusive access. For a confirmatory replication, freeze the complete analysis program, environment, failure handling and contrasts before release of test labels. Use an independent custodian or timestamped registration. Record requested and independently verified model identities separately.

## Evidence needed for a broader scientific claim

The strongest next study would combine an externally held test collection, repeated development partitions, matched proposal controls and an additional decision horizon. It should estimate whether updating the rule improves *subsequent* gains under common starting conditions, quantify the harm from incorrect admissions and test recovery after a poor rule change. A prospective comparison with an established iterative screening system would address practical value. These additions belong in a new protocol. The original analysis should remain intact, including failures and null contrasts. Evidence about literature selection alone cannot establish improvement in protein engineering or experimental discovery.
