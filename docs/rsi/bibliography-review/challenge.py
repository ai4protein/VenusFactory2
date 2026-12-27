"""Compare review rules on one common offer with a single history cutoff."""

import episodes
from agent.scientist.evidence_lab.sequential_review import Comparison, Ledger, Policy


def _score(policy, cases):
    """Score each case under a fixed rule, without carrying outcomes forward."""
    start = Ledger(prior=policy, learn=False)
    return tuple(episodes.episode(start, case, row)[1] for case, row in cases)


def compare(stages: list[list[int]], prior: Policy) -> dict:
    """Fit on the first half of one offer and return second-half episode details.

    Each row contains initial, trial, monitoring and follow-up differences in
    internal score units. Only the fixed default produces calibration records.
    The selected-history comparison requires all three default votes to pass.
    """
    if type(prior) is not Policy:
        raise ValueError("Expected a review policy")
    if type(stages) is not list or not stages or len(stages) % 2:
        raise ValueError("Expected two equal nonempty halves")
    if any(type(row) is not list or len(row) != 4 for row in stages):
        raise ValueError("Expected four observations per episode")

    parent = episodes.key("challenge-reference")
    proposal = episodes.key("challenge-offer")
    cases = [(Comparison(episodes.key("challenge", i), parent, proposal), row)
             for i, row in enumerate(stages)]
    split = len(cases) // 2
    default = Policy()
    history = _score(default, cases[:split])
    selected = tuple(r for r in history if r.review.action == "retain")
    policies = {
        "default_fixed": default,
        "default_fit": default.calibrate(history),
        "prior_fixed": prior,
        "prior_fit": prior.calibrate(history),
        "prior_selected": prior.calibrate(selected),
    }
    return {name: [episodes.details(r) for r in _score(policy, cases[split:])]
            for name, policy in policies.items()}
