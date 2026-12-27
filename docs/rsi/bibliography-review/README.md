# Replaying Scientist's bibliography decisions

The code here measures retrospective retrieval and the review of proposed changes. It uses [Scientist's offline reviewer](../../../src/agent/scientist/evidence_lab/bibliography_review.py) and [delayed decision ledger](../../../src/agent/scientist/evidence_lab/sequential_review.py). Neither can change a running service. The first [task](FRAME.md) is to identify missing references in reviews. The second is to decide which proposed methods to try, install and keep. A ranking hit is evidence about an indexed citation. It does not measure scientific validity.

The [five-generation results](RESULTS.md) and [numeric archive](measurements/evidence.json) include the failed delivery. The evidence supports a conditional replay of decisions. The common diagnostic failed the prespecified requirements for sustained improvement. The [new rule interface](GATE_RULES.md) is evaluated separately.

An [exploratory replay](CARRYOVER.md) examines changes of incumbent over later rounds. It uses the original anonymous measurements with the proposals held fixed. It does not change future decisions.

A [single-vote replay](SINGLE_VOTE.md) measures what one different decision could have achieved with the same downstream reviewer. It compares two ways of learning from previous errors against fixed choices and a change in the pairing of earlier feedback.

## What the evaluator sees

A policy sees the matched hit differences revealed up to the current decision. The earlier method and proposal each use the same number of reading slots. An offer requires all four evaluations. Completing a declined offer supplies counterfactual evidence for future reviews, at additional offline scoring cost. A hidden time window or missing measurement must never be treated as zero gain. In the historical comparison, six lines share their first generation across four feedback conditions. This design does not provide 24 independent writing histories.

The [cohort](COHORT.md) and [allocation](MEASUREMENT.md) precede scoring. The [baseline](RANKING.md) is selected on the calibration sample. The [development design](DEVELOPMENT.md) states how to evaluate the matched arms. The [checkpoint protocol](CHECKPOINTS.md) and [precision screen](PRECISION.md) are later specifications for the still separate diagnostic and future planning. Keep the [exploratory checks](EXPLORATORY.md) distinct.

## Local use without a writer or article data

Run from the repository root with Python 3.12 or newer and NumPy. On a Unix shell use the following commands. The two study directories have separate module namespaces and run in separate processes.

```sh
export PYTHONPATH="$PWD:$PWD/src"
python -B -W error -m unittest discover -s tests/rsi -p test_bibliography_review.py
(cd docs/rsi/attention-review && python -B -W error -m unittest discover)
(cd docs/rsi/bibliography-review && python -B -W error -m unittest discover)
```

For PowerShell use the following commands.

```powershell
$env:PYTHONPATH = "$PWD;$PWD/src"
python -B -W error -m unittest discover -s tests/rsi -p test_bibliography_review.py
python -B -W error -m unittest discover -s docs/rsi/attention-review
python -B -W error -m unittest discover -s docs/rsi/bibliography-review
```

For an available numerical archive pass its directory to the following command. It reads the packaged budget, templates, allocation summaries, anonymous hit counts and diagnostic ranking measurements. No credentials or provider access are required.

```sh
python -B docs/rsi/bibliography-review/evidence.py /path/to/numeric-archive
```

The [independent recount](recount.py) needs the locally protected original questions and answer projections. A public numerical replay checks the inference from recorded hits, including the decision thresholds and all four opportunities. It cannot establish that the original article links were correct. Measurement of model service depends on the private event stream. A missing service identity remains unknown. The query profile records what was requested.

The [matching sensitivity](PAIRING.md) additionally tests how the gate uses the pairing of old evidence and returns. Run `python -B docs/rsi/bibliography-review/pairing.py /path/to/numeric-archive /path/to/new-folder` for the individual and grouped results. The `altered` column indicates a changed sequence and `rematched` a changed multiset of quadruples. Only the latter can change the fitted rule.

The [decision cost analysis](MECHANISM.md) explains how to regenerate seven CSV tables and compare a recalibrated rule with its own prior.

The [later-panel analysis](FORWARD.md) compares versions on the same questions after resetting their lower ledgers. The [threshold learner](GATE_RULES.md) is a separate implementation for future testing. It did not generate the original observations.

## A minimal offline example

The supplied counts are synthetic. The two files of recommendations must have been evaluated on identical questions. Hash the complete versioned program including the proposed review rule before proposing it. The API checks that a known identifier is never attached to a different rule. The caller establishes the initial binding between program content and identifier.

```python
from agent.scientist.evidence_lab.bibliography_review import (
    BibliographyReviewer, PairedHits, Policy, Strategy,
)

parent = Strategy("1" * 64, Policy())
candidate = Strategy("2" * 64, Policy(penalty=(1, 2, 2)))
reviewer = BibliographyReviewer(parent)
case = "3" * 64
vote = reviewer.propose(case, parent.fingerprint, candidate, PairedHits(100, 14, 13))
assert vote.next_stage == "trial" and vote.assigned == candidate.fingerprint
vote = reviewer.observe(case, "trial", PairedHits(100, 16, 14))
vote = reviewer.observe(case, "monitor", PairedHits(100, 10, 15))
assert vote.assigned == parent.fingerprint
outcome = reviewer.observe(case, "follow_up", PairedHits(100, 18, 14))
assert outcome.status == "restore" and reviewer.incumbent == parent
assert outcome.result.losses["wrong_restore"] > 0
```

The candidate did better on the follow-up. The missed follow-up gain is observable because both methods were scored even after the decision. The ledger uses this completed comparison to recalibrate future cutoffs. It does not rewrite the earlier vote.

## How to audit a run

* [Calls](writing.py) use one private reservation per wave. [Metering](metering.py) reconciles event counters from successful and failed calls. A reconnect is not an extra writing opportunity.
* [Release](release.py) binds the phase, ordered roster, digest of the exclusion mask and paired projection digests. The verifier and scorer run in different processes with a protocol boundary. They share the local user's filesystem permissions.
* [Scoring](evaluation.py) uses the paired label projection and the bank for that phase. [Episodes](episodes.py) records integer results. [Check path](check_path.py) recalculates weight changes, votes and loss. [Upper review](upper_review.py) independently evaluates all four stage differences. [Scientist replay](scientist_replay.py) tests the actual library API using the original matched hit totals.
* [Anonymous replay](numeric_replay.py) reconstructs the prompt hashes and the scheduled decisions. [Diagnostic replay](diagnostic_trace.py) requests only the anonymous ranking measurements exercised by the frozen programs. It refuses unavailable or extraneous measurements.
* [Exploration](exploration.py) compares alternative block widths and removes error channels without supplying results to an author. [Assessment](assessment.py) handles only the frozen development diagnostic. The later cohorts need a distinct design with its own evidence standard.
