# Evidence screening and recursive decision updates

[Main findings](results.md) · [Rule changes and transfer](governance/results.md) · [2019 calibration](calibration/results.md) · [Readiness](readiness.md) · [Methods review](methods_review.md) · [Manuscript audit](claims_audit.md) · [Verification](validation.md)

This directory records two offline Scientist studies of bibliographic decisions. The first asks whether feedback improves ranking and admission. The second asks whether the current admission rule can judge a proposed change to itself. A later threshold calibration replay uses an additional year and no new calls. Neither script replaces the deployed policy. No prompt contains review text. Only the protocol, numeric results and short proposed rules enter the experiment.

A [follow-up on protein literature](../attribution-study/README.md) tests whether the correspondence between errors and proposals matters. A [separate post hoc calculation](calibration/support.md) checks how often a different decision changes the retained ranking.

## Reproduce the archived results

From the repository root, run the following command with Python 3.12 or newer. The replay uses the standard library. It needs no account, API key, network connection or local Codex installation.

```sh
python -B -S -m scripts.evidence_lab.replay_screening --workers 3
```

The command checks both call manifests, then runs all analyses from stored decisions and numeric rankings. It also verifies the results with separately written implementations. It never dispatches a proposal. Omit the worker option for sequential execution. Optional figures use Matplotlib and the archived estimates.

```sh
python -B -m scripts.evidence_lab.plot_screening ../screening-figures
```

## What each file answers

| Question | Inputs and outputs |
|---|---|
| How were the reviews assigned? | [Protocol](PROTOCOL.md), [sources](sources.md), [review inventory](corpus.json), [ranking hashes](rankings.json) and [numeric rankings](rankings/) |
| What did the model see? | [Dispatch record](dispatch.json), [raw calls](calls/), [usage](usage.csv), [receipt hashes](locked.json) and [analysis commitment](analysis_lock.json) |
| Which changes were retained? | [Decision histories](decisions.json) and [review-level counts](recall.csv) |
| Did the rules transfer? | [Common comparisons](panel.json) and [paired estimates](results.json) |
| Why did proposals fail? | [One-step alternatives](diagnostic.json) and [family sensitivity](sensitivity.md) |
| How did conventional screening perform? | [ASReview procedure](active_reference.md) and [selected records](active_results.json) |
| What changed on a different source? | [External protocol](external/PROTOCOL.md), [sources](external/sources.md), [topic counts](external/cohorts.json) and [rule assessments](external/directed.json) |
| Can a rule evaluate its own replacement? | [Follow-up protocol](governance/PROTOCOL.md), [dispatch](governance/dispatch.json), [proposals](governance/calls/), [usage](governance/usage.csv), [decisions](governance/decisions.json), [transfer](governance/results.json) and [lock](governance/locked.json) |

The two earlier CLEF comparisons and the 2019 transfer start without a seed. The original SYNERGY+ experiment charges the seed against the budget and excludes it from recall. The original G1 proposal and the first governance proposal are each shared within paired paths. Physical requests are counted once in their respective usage tables. Reasoning and cached tokens are subsets of reported output and input tokens. Blank fields are unknown.

## Rebuild from upstream data

The release includes numeric features and final labels. Article titles, abstract text and third-party ranking files are excluded. To reacquire the archives, follow [SYNERGY+ sources](sources.md) and [CLEF sources](external/sources.md). Use an empty destination for a fresh build. The independent corpus check also compares archived labels and the original source digests.

```sh
python -B -m scripts.evidence_lab.screen_corpus ../screening-validation/raw --output ../screening-validation/rebuilt
python -B -m scripts.evidence_lab.check_screen_corpus --raw ../screening-validation/raw
python -B -m scripts.evidence_lab.screen_external_corpus ../screening-validation/clef-external
```

Compare the rebuilt inventory and ranking files byte for byte with this directory. Numeric rankings may be sensitive to tokenization and floating point libraries. The recorded reference environment used Python 3.14.3 on Windows. Repeating the [ASReview analysis](active_reference.md) from raw inputs needs its separate dependencies. Replaying previously selected IDs does not rerun the classifier.

## Scope of the controls

The dispatch files identify local inputs, model arguments and planned slots. A separate first-study analysis hash was recorded while collection was ongoing. These are reproducibility checks, not third-party timestamps. The second dispatch also commits to the transfer scoring program and the digest of the previously prepared external aggregate. The source papers already describe the submitted rankings. Generalization here means transfer of a fixed rule across archived data sources.

All model calls used the local desktop profile requesting `gpt-6.3-astra` at `ultra` with model tools disabled. The CLI did not return an independently verified model identity or monetary charge. The archived acquisition programs are for provenance. Their collection options can consume desktop quota on a fresh experiment. Use only the offline replay above for validation. The model outputs remain data and no response is executed as code.
