# Protein literature transfer, study 5

## Question

Can outcomes from previous literature screening attempts identify a useful policy update in a later protein engineering cohort? The primary scientific task is to prioritize publications indexed as reviews. The target is a bibliographic flag. Performance on the task gives no estimate of protein engineering performance.

The previous study is entirely historical. Its calibration errors motivated the design. Use no 2025 outcome for learning, selecting, tuning or rerunning strategies. Freeze the protocol, record hashes and trial budgets before the run. Publish the prediction digest before the first evaluation. Keep every rejection, reversal, unsuccessful probe and unsuccessful study. Acceptance of software depends on replay and tests, independently of study outcomes.

## New cohorts

Use Europe PMC MED citations with publication year 2025 and each exact phrase in TITLE_ABS, in the order below. Keep the first eligible occurrence by topic, then lexical PMID. Apply the earlier publication type and metadata rules. Exclude prior records and duplicates by PMID, nonempty DOI or normalized title hash. Count a paper as positive only when its publication type tokens include review. Modern indexing can be incomplete. Only nontechnical title cues from the previous study enter the local models.

| Topic | Returned | Eligible | Journal groups |
| --- | ---: | ---: | ---: |
| protein engineering | 622 | 622 | 254 |
| protein folding | 763 | 749 | 393 |
| protein structure | 1633 | 1561 | 586 |

Four entries lack required metadata and 82 are duplicates. No eligible entry overlaps the previous cohort on the registered identifiers. Keep 2025 labels separate from learning and search. This is a retrospective test using a public snapshot and programmatic masking.

| File | SHA-256 |
| --- | --- |
| records.jsonl | e49837019971b5e127c140989ddb55493ca80b25939d1b2f5e47377e9a7c1095 |
| prior.jsonl | 485c501801c0491f49a67adae0670c82a59309b1350f5343f40d3671462cdb2b |
| history.jsonl | f56296abbc9ee24e23289023aea1d5dbf56de61339517100f927fa77ebf3b9f3 |
| decisions.json | 767738363b46f69c91fec90d2dd61834ccf8adaba8ed00c1081de8ab853c3091 |

## Information and decisions

Use the [previous study](REVIEW_RQ34.md) and its [receipt](review_rq34/receipt.json). Read the preceding 1,440 decisions across all arms and domains, including failed transfers. Reconstruct which screening programs the parent and proposed child would have selected on the original recipient calibration sample, and their later journal-mean gain. A proposal selecting the same program cannot change the current screening probabilities. Handle it separately, retaining its record. Of remaining observations keep one per historical domain, seed, round and identical audit feature vector to prevent repeated arms reweighting one comparison.

Fit two ridge regressions for later recipient gain. Both use the child-minus-parent change in five screening coefficients and three calibration diagnostics (gain, dispersion and size), the historical protein recipient indicator and its interactions with these eight changes, the source gate gain, standard error, optimism-adjusted forecast and uncertainty under the earlier controller. The second also uses the subsequent audit gain and its standard error. Standardize in each fit, use ridge penalty 10 and a free intercept. Refit after deleting each historical seed across all domains. Use the jackknife standard error of the predicted mean to describe sensitivity to historical search seeds. This quantity does not capture all sources of uncertainty.

Apply the frozen regressions to 24 new paired search seeds 24–47. Use the original medical imaging and cardiac rehabilitation source blocks and the original local protein engineering fit and calibration cohorts. The new historical regressions can learn from 2020–2024 outcomes. The local logistic fits and search calibration still use 2000–2009 and 2010–2011. For each source round G1–G4 update proposal location, spread, diversity and selection weights from all probed results as before. Recompute the optimism correction using completed gate and audit pairs, including those for rejected proposals. Commit the provisional decision before reading the current audit block. The new rule accepts a changed program provisionally if predicted gain exceeds its jackknife standard error. Roll back when the audit-stage prediction is negative. Round margins to ten decimals. Restore the complete incumbent policy on reversal. Do not revise the two historical regressions on the new outcomes.

Compare **transfer** with the previous adaptive controller (**legacy**), **always**, **frozen**, **static**, and the new acceptance rule without reversal (**veto**). Include the unchanged local logistic classifier (**base**). Every search arm expends the same proposal, calibration and audit budget, with the same paired tapes. The new learner has additional historical feedback. This comparison tests the entire decision procedure, including access to feedback. Apply the very same policies to all three new cohorts. There are 24 trajectories per arm and 96 decisions per arm, with three paired sets of consequences. The cohorts are not three independent replications of the policy learning process.

## Outcomes

Average squared probability error first within each journal, then equally over journals and seeds. Report the primary protein engineering cohort separately. Define gain at checkpoint g as frozen minus transfer loss. For RQ3 test its four consecutive increments and total change. For RQ4 test G4 losses of legacy, always, static and veto each minus transfer. Add two secondary contrasts, the G4 gains in protein folding and protein structure. Require every contrast in each respective RQ family to have adjusted lower bound and interval width above 1e−12 for that claim. Do not pool domains or exchange the primary cohort after evaluation.

Use 50,000 paired bootstrap draws per topic, one PCG64 stream seeded 20261223. For each topic in order run 100 batches of 500. Draw 24 seed indices and then the original number of lexically ordered journal indices with replacement and cross their multiplicities. Share draws across arms and generations within each topic. Use linear percentile limits 0.05/22 and 1−0.05/22 across the eleven contrasts. Inference is conditional on the earlier data, strategy class and cohort definitions. As descriptive diagnostics retain the direction of each transfer against the prior incumbent, the predicted and realized gain and recall at a fixed top fifth of each topic (round up, lexical PMID ties).
