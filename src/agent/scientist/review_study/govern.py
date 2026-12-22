"""Precommit a gate decision, then use an independent audit and remember every pair."""

from __future__ import annotations

import math
from copy import deepcopy

_LEARNED = {"adaptive", "veto"}
_ARMS = _LEARNED | {"always", "frozen", "static"}


def _score(score: dict) -> None:
    if (
        type(score) is not dict
        or score.keys() != {"gain", "se"}
        or any(type(x) is not float or not math.isfinite(x) for x in score.values())
        or score["se"] < 0
    ):
        raise ValueError("Expected finite float gain and nonnegative finite float se")


def _calibrate(memory: list) -> tuple[float, float]:
    """Shrink towards zero bias with one zero error, including it in the predictive spread."""
    if type(memory) is not list:
        raise ValueError("Expected a list of paired scores")
    errors = [0.0]
    for pair in memory:
        if type(pair) is not dict or pair.keys() != {"gate", "audit"}:
            raise ValueError("Expected paired gate and audit scores")
        _score(pair["gate"])
        _score(pair["audit"])
        errors.append(pair["gate"]["gain"] - pair["audit"]["gain"])
    m = len(errors)
    optimism = sum(errors) / m
    spread = math.hypot(*(e - optimism for e in errors)) * math.sqrt((1 + 1 / m) / m)
    if not math.isfinite(optimism) or not math.isfinite(spread):
        raise ValueError("Nonfinite gate calibration")
    return optimism, spread


def propose(arm: str, memory: list, gate: dict) -> dict:
    """Decide from completed rounds and the current gate alone."""
    if type(arm) is not str or arm not in _ARMS:
        raise ValueError("Unknown search arm")
    _score(gate)
    optimism, spread = _calibrate(memory)
    if arm not in _LEARNED:
        optimism = spread = 0.0
    forecast = gate["gain"] - optimism
    uncertainty = math.hypot(gate["se"], spread)
    if not math.isfinite(forecast) or not math.isfinite(uncertainty):
        raise ValueError("Nonfinite forecast or uncertainty")

    if arm in _LEARNED:
        threshold = uncertainty
        accept = round(forecast - threshold, 10) > 0
        reason = "forecast_above_uncertainty" if accept else "insufficient_forecast"
    elif arm == "static":
        threshold = 0.0
        accept = round(forecast, 10) > 0
        reason = "positive_gate" if accept else "nonpositive_gate"
    else:
        threshold = None
        accept = arm == "always"
        reason = "unconditional_update" if accept else "frozen_policy"
    return {
        "accept": accept,
        "reason": reason,
        "history_size": len(memory),
        "gate_gain": gate["gain"],
        "gate_se": gate["se"],
        "optimism": optimism,
        "forecast": forecast,
        "uncertainty": uncertainty,
        "threshold": threshold,
    }


def _audit_weight(uncertainty: float, audit_se: float) -> float:
    """Add the sum of both variances to each before inverse-variance weighting.

    This limits the influence of a single noisy precision estimate to two thirds.
    """
    scale = max(uncertainty, audit_se)
    if scale == 0:
        return 0.5
    gate_var = (uncertainty / scale) ** 2
    audit_var = (audit_se / scale) ** 2
    return (2 * gate_var + audit_var) / (3 * (gate_var + audit_var))


def close(arm: str, memory: list, gate: dict, preliminary: dict, audit: dict) -> tuple[dict, list]:
    """Verify the sealed gate verdict before consulting the audit. Never mutate inputs."""
    expected = propose(arm, memory, gate)
    if (
        type(preliminary) is not dict
        or preliminary.keys() != expected.keys()
        or any(type(preliminary[k]) is not type(v) or preliminary[k] != v for k, v in expected.items())
    ):
        raise ValueError("Preliminary decision does not match gate replay")
    _score(audit)
    action = "accept" if expected["accept"] else "reject"
    reason = expected["reason"]
    weight = combined = None
    adverse = round(audit["gain"], 10) < 0
    if action == "accept" and arm == "adaptive":
        weight = _audit_weight(expected["uncertainty"], audit["se"])
        combined = (1 - weight) * expected["forecast"] + weight * audit["gain"]
        if adverse and round(combined, 10) < 0:
            action, reason = "rollback", "adverse_audit_and_combined_forecast"
        else:
            reason = "audit_outweighed_by_gate" if adverse else "nonnegative_audit"
    elif action == "accept" and arm == "static":
        if adverse:
            action, reason = "rollback", "negative_audit"
        else:
            reason = "nonnegative_audit"
    elif action == "accept" and arm == "veto":
        reason = "rollback_disabled"
    final = {
        **expected,
        "gate_reason": expected["reason"],
        "action": action,
        "reason": reason,
        "audit_gain": audit["gain"],
        "audit_se": audit["se"],
        "audit_weight": weight,
        "combined_forecast": combined,
    }
    final["gate_accept"] = final.pop("accept")
    return final, [*deepcopy(memory), {"gate": gate.copy(), "audit": audit.copy()}]
