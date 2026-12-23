"""Synthetic screening rules for the literature fallback controller."""

import ast

import pytest

from agent.scientist.literature_fallback.expression import check, decide


def test_screening_rule():
    values = {
        "initial": -0.2,
        "initial_se": 0.1,
        "revised": 0.6,
        "revised_se": 0.1,
        "gate_gain": 0.3,
        "gate_se": 0.02,
        "audit_gain": 0.5,
        "audit_se": 0.1,
    }
    rule = (
        "revised - 2 * revised_se > abs(initial) + initial_se and "
        "min(gate_gain, audit_gain) >= max(gate_se, audit_se) "
        "and not (-1.0 < audit_gain <= +0.1 or gate_gain == 0)"
    )
    assert check(rule) is None
    assert decide(rule, values) is True
    assert decide(rule, {**values, "gate_gain": 0}) is False
    assert decide(rule, values) is True
    assert decide("1 != 2 and 3 >= 2 > 1", {}) is True
    assert decide("not (2 <= 2) or initial < 0", {"initial": 1}) is False


def test_bounds():
    rule = "1 < 2"
    assert check(rule.ljust(1000)) is None
    with pytest.raises(ValueError):
        check(rule.ljust(1001))
    # Arithmetic operators and Load contexts count toward the node ceiling.
    rule = " + ".join(["initial"] + ["1"] * 38) + " > 0"
    assert len(list(ast.walk(ast.parse(rule, mode="eval")))) == 120
    assert check(rule) is None
    with pytest.raises(ValueError):
        check(rule.replace(" > 0", " > revised"))


@pytest.mark.parametrize(
    "expr",
    [
        "",
        None,
        [],
        "1",
        "initial",
        "return initial > 1",
        "def f(): return 1",
        "a = 1",
        "1 < 2; 3 < 4",
        "1 < 2\n3 < 4",
        "initial / 2 > 0",
        "initial ** 2 > 0",
        "1 // 2 == 0",
        "1 % 2 == 1",
        "1 << 2 > 0",
        "initial.real > 1",
        "initial[0] > 1",
        "abs(x=1) > 1",
        "max(1) > 0",
        "min(1,2,3) == 1",
        "abs(1,2) > 0",
        "abs(*[1]) > 0",
        "round(1) == 1",
        "(lambda: 1)() > 0",
        "unknown > 0",
        "True",
        "False == 0",
        "'2' == 2",
        "2j != 0",
        "None == 0",
        "not 1",
        "initial or revised",
        "(1 > 0) + 1 == 2",
        "abs(1 == 1) > 0",
        "1 < (2 < 3)",
        "1 in [1]",
        "1 < 2 or (bad > 0)",
        "1e400 > 0",
        "1e308 * 2 > 0",
        "1e308 * 2 < initial",
        "ｉｎｉｔｉａｌ > 0",
        "1 > 0 # comment",
        "\x00",
        "(" * 400 + ")" * 400,
        "(initial := 1) > 0",
        "1 < 2 or abs(initial, 1) > 0",
        "0 > 1 and 1/0 > 0",
        "initial > 1 if gate_gain > 0 else initial < 0",
        "max((1 > 0), initial) > 1",
        "1 < 2 or (1e308 * 5) > initial",
        "9" * 400 + " > 0",
        "9" * 200 + " * " + "8" * 200 + " < 0",
    ],
)
def test_invalid_rules_are_rejected_statically(expr):
    with pytest.raises(ValueError):
        check(expr)
    with pytest.raises(ValueError):
        decide(expr, {})


@pytest.mark.parametrize(
    "data",
    [None, [], {}, {"unknown": 1}, {"initial": 1, "other": 0}, {"initial": 1, "gate_se": float("nan")}],
)
def test_missing_or_invalid_observations(data):
    with pytest.raises(ValueError):
        decide("initial > 0", data)


@pytest.mark.parametrize("value", [True, False, None, 1j, "2", float("nan"), float("inf"), -float("inf"), 10**400])
def test_valid_number_required(value):
    with pytest.raises(ValueError):
        decide("initial > 0", {"initial": value})


def test_invalid_values_in_otherwise_unused_branches():
    with pytest.raises(ValueError):
        decide("1 < 2 or revised > 0", {})
    rule = "1 > 2 and initial * 2 > 0"
    assert check(rule) is None
    with pytest.raises(ValueError):
        decide(rule, {"initial": 1e308})
