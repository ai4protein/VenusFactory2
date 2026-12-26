# Selecting changes to a literature ranking procedure

[Findings](results.md) · [Protocol](PROTOCOL.md) · [Pilot](pilot/README.md) · [Reproduction checks](validation.md) · [Interpretation](claims.md)

This is an offline evaluation of Scientist. Each version specifies how to choose between two rankings and how to judge a proposed change to that procedure. The resulting paper lists are scored by recovery of bibliographic links. There is no intervention, model training on biological outcomes, production self-update or deployment change.

## Reproduce the numerical analysis

Use an LF checkout, Python 3.12 or later and the repository root. The following commands use only the standard library. They require neither network access nor credentials. Do not use collection or creation flags for replay.

```sh
python -E -X utf8 -B -S -m scripts.evidence_lab.evaluate_direct_review
python -E -X utf8 -B -S -m scripts.evidence_lab.direct_lag
python -E -X utf8 -B -S -m scripts.evidence_lab.check_direct_delivery
```

The first command reconstructs prompt sharing, model delivery, all 120 logical transitions, calibration, the original contrasts and the [mechanism checks](MECHANISMS.md). It starts external assessment from [numerical top-ten credits](panel.json). The other two commands check [when a new judge can first act](REVIEW.md) and [joint masking of missing proposals](DELIVERY.md). They do not dispatch requests. Creation commands refuse to replace existing results.

## Evidence trail

| Files | Contents |
| --- | --- |
| [Dispatch](dispatch.json), [calls](calls), [receipt hashes](locked.json) | Development cohorts, assignment, profiles, proposals, usage, retries and errors |
| [Decisions](decisions.json), [independent reconstruction](development.json) | Observed choices and alternatives, including those rejected |
| [Methods](methods.json), [fitted checkpoints](fits.json), [fixed-stream replay](reselection.json), [frozen inputs](frozen.json) | Scoring rules and calibrated versions |
| [Acquisition](acquisition), [source checks](sources.json), [panel](panel.json) | Source receipts, aggregate inventories and all numerical scores |
| [Results](results.json), [summary](summary.json), [mechanisms](mechanisms.json), [evaluation](evaluation.json) | Path, checkpoint and group losses, contrasts, error transitions and hashes |
| [Timing and donor checks](sensitivity.json), [matched delivery fits](delivery_fits.json), [matched delivery scores](delivery_results.json) | Descriptive checks following review and observed timeouts |

The numerical panel has one row per group. Each row contains six queries, nine pools per query and 16 integer credits per pool. A credit of 1,000 basis points represents one of the ten selected titles. In the results, `losses[method][path][generation][group]` is the mean two-period loss in percentage points. `supervisor` has the same axes with a triple of groups in the last dimension. Path identifiers start at 1. Generation index 0 denotes the neutral rule. Never sum token totals across logical recipients to measure physical usage.

## Source reconstruction

The public files include acquisition rules and hashes, without paper titles or the local caches. Rebuilding the original credit arrays from source requires the same dated Europe PMC projections and earlier inventories, including the [previous study](../review-inheritance/README.md). The cache parent contains `direct-review-validation`, `direct-replication-validation`, `review-inheritance-validation` and the older inventories resolved by the historical readers. With these exact inputs available, run

```sh
python -E -X utf8 -B -S -m scripts.evidence_lab.evaluate_direct_review --verify-source "$CACHE_PARENT"
```

The [source checker](../../../scripts/evidence_lab/check_direct_sources.py) reconstructs pooling, fusion, top-ten membership and credit. It shares the underlying bibliographic projection and component rankers. The [numerical checker](../../../scripts/evidence_lab/check_direct_review.py) reconstructs fits and external losses. An updated online index can differ from the archived responses. The checks establish agreement on the supplied inputs. They cannot certify independent custody of those inputs or the first time anyone could have viewed a score.

## Additional outputs

Run `python -E -X utf8 -B -S -m scripts.evidence_lab.check_direct_ceiling` for the [exploratory bound](ceiling.json). For each year it minimizes total two-period loss over all 201 × 101 × 201 allowed supervisory thresholds and weights, either separately per path or under a single shared choice. All outcomes enter the calculation. Only values of the objective are returned. This diagnostic was added during G5, after the main methods were sealed. It never supplies a proposal, calibration value or selected policy.

Run `python -E -X utf8 -B -S docs/rsi/direct-review/tables.py` to regenerate the [numerical tables](tables.md) from the archived decisions and losses. The [screening feasibility note](feasibility/README.md) examines the scale of a different human judgment task without using its labels for model evaluation.
