"""Minimum model requests and retry ceilings for one four-role Scientist episode."""

REVIEW_RESERVE = 3
# One initial request each for PI, CB and MLS, plus the independent review.
MIN_EPISODE_CALLS = 3 + REVIEW_RESERVE


def request_ceiling(role, model_calls):
    """Maximum cumulative calls available to this role before the next phase."""
    reserve = {"PI": 2 + REVIEW_RESERVE, "CB": 1 + REVIEW_RESERVE,
               "SC": 0, "REVIEW": 0}.get(role, REVIEW_RESERVE)
    return max(0, model_calls - reserve)
