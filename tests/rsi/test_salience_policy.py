"""Synthetic calibration, timing and restricted-program tests. No corpus inputs."""
from fractions import Fraction
import json

import numpy as np
import pytest

from agent.scientist.evidence_lab import salience as policy


RULE = {"edit": 1, "trial": "a", "keep": ["add", "a", "b"]}
SCALE = 10**9


def response(program):
    return json.dumps(dict(hypothesis="h", rationale="r", falsifier="f",
                           program=json.dumps(program)))


def tasks():
    # A full edit in the first stratum earns exactly linear minus quadratic.
    wanted = np.array([[-5, 5, 50, 60, 70, 80], [1, 3, -1, -3, 90, 91],
                       [3, 3, -1, -2, 6, 7]], dtype=np.int64)
    x = np.zeros((3, 8, 3, 2), dtype=np.int64)
    x[:, :, 0, 1] = 1
    x[:, 2:, 0, 0] = wanted + 1
    return x, wanted


def test_choices_charge_trial_even_when_withdrawn():
    x, expected = tasks()
    original = x.copy()
    delta, gains, actions, utility = policy.apply(RULE, x)
    np.testing.assert_array_equal(x, original)
    np.testing.assert_array_equal(delta, [[10000, 0, 0]]*3)
    np.testing.assert_array_equal(gains, expected)
    np.testing.assert_array_equal(actions, [0, 1, 2])
    np.testing.assert_array_equal(utility, [0, -4, 10])
    judge = dict(RULE, edit=-1, trial=1, keep=1)
    alternate = policy.apply(RULE, x, judge=judge)
    np.testing.assert_array_equal(alternate[0], delta)
    np.testing.assert_array_equal(alternate[1], gains)
    np.testing.assert_array_equal(alternate[2], [2, 2, 2])
    np.testing.assert_array_equal(alternate[3], [260, 177, 10])


def test_observation_boundaries():
    x, _ = tasks()
    delta, gains, choice, score = policy.apply(RULE, x)
    x[:, 6:, 0, 0] += 100
    after_c = policy.apply(RULE, x)
    np.testing.assert_array_equal(after_c[0], delta)
    np.testing.assert_array_equal(after_c[1][:, :4], gains[:, :4])
    np.testing.assert_array_equal(after_c[2], choice)
    np.testing.assert_array_equal(after_c[3]-score, [0, 0, 200])
    x[:, 4:6, 0, 0] = [[200, 200], [200, 200], [-200, -200]]
    after_b = policy.apply(RULE, x)
    np.testing.assert_array_equal(after_b[0], delta)
    np.testing.assert_array_equal(after_b[2], [0, 2, 1])
    np.testing.assert_array_equal(after_b[2] > 0, choice > 0)
    x[:, 2:, :, :] = 0
    np.testing.assert_array_equal(policy.apply(RULE, x)[0], delta)


def test_single_task_and_multiaxis_batches_agree():
    x, _ = tasks()
    batch = np.stack([x, x[::-1]])
    results = policy.apply(RULE, batch)
    assert [a.shape for a in results] == [(2, 3, 3), (2, 3, 6), (2, 3), (2, 3)]
    for index in np.ndindex(2, 3):
        individual = policy.apply(RULE, batch[index])
        for part, whole in zip(individual, results, strict=True):
            np.testing.assert_array_equal(part, whole[index])


def rounded(x):
    """Exact half-away rounding, independent of the vectorized integer implementation."""
    return (1 if x >= 0 else -1)*int(abs(x) + Fraction(1, 2))


def test_brier_difference_against_article_weighted_predictions():
    # Titles contribute equally despite unequal heading counts. Each period
    # repeats these articles. Compute squared losses on probabilities directly.
    articles = [[(0, Fraction(1, 4), 1)], [(1, Fraction(1, 2), 0), (2, Fraction(1, 2), 1)]]
    stats = np.zeros((6, 3, 2), dtype=np.int64)
    delta = np.array([10000, -5000, 1234], dtype=np.int64)
    expected = 0
    for article in articles:
        weight = Fraction(1, len(articles)*len(article))
        for k, p, y in article:
            slope = p*(1-p)
            edited = p + Fraction(int(delta[k]), 10000)*slope
            expected += weight*((p-y)**2 - (edited-y)**2)
            for col, term in enumerate((2*slope*(y-p), slope**2)):
                value = term*weight*SCALE
                assert value.denominator == 1
                stats[:, k, col] += int(value)
    np.testing.assert_array_equal(policy.improvements(delta, stats), [rounded(expected*SCALE)]*6)


def test_round_once_after_strata_including_negative_half_ties():
    obs = np.zeros((6, 3, 2), dtype=np.int64)
    obs[:, :, 0] = [[1, 0, 0], [-1, 0, 0], [1, 1, 0], [-1, -1, 0], [1, -1, 0], [1, 1, 1]]
    result = policy.improvements(np.full(3, 5000, dtype=np.int64), obs)
    np.testing.assert_array_equal(result, [1, -1, 1, -1, 0, 2])


def test_bounded_integer_intermediates_against_python_integers():
    rng = np.random.default_rng(481)
    obs = rng.integers(-SCALE, SCALE+1, size=(37, 6, 3, 2), dtype=np.int64)
    obs[..., 1] = abs(obs[..., 1])
    delta = rng.integers(-10000, 10001, size=(37, 3), dtype=np.int64)
    obs[0, :, :] = [-SCALE, SCALE]
    delta[0] = 10000
    answer = policy.improvements(delta, obs)
    assert answer.dtype == np.int64 and int(answer[0, 0]) == -6*SCALE
    for k, t in np.ndindex(37, 6):
        exact = 0
        for d, (lin, quad) in zip(delta[k].tolist(), obs[k, t].tolist(), strict=True):
            factor = Fraction(d, 10000)
            exact += factor*lin-factor**2*quad
        assert int(answer[k, t]) == rounded(exact)


def test_context_and_edit_bounds_with_no_support():
    f = np.array([[[2, 1], [0, 0], [-3, 2]], [[0, 1], [0, 0], [-21, 1]]], dtype=np.int64)
    env = policy.context(f)
    np.testing.assert_allclose(env["d"], [.5, 0, -2])
    np.testing.assert_allclose(env["u"], [1, 0, -.75])
    np.testing.assert_allclose(env["v"], [0, 0, -2])
    np.testing.assert_allclose(env["m"], [-2])
    np.testing.assert_allclose(env["n"], [1e-6, 0, 1.5e-6])
    np.testing.assert_allclose(env["N"], [2.5e-6])
    np.testing.assert_array_equal(env["k"], [0, 1, 2])
    np.testing.assert_array_equal(policy.edit(policy.DEFAULT, f), [1250, 0, -5000])
    np.testing.assert_array_equal(policy.edit(dict(RULE, edit="d"), f), [5000, 0, -10000])
    np.testing.assert_array_equal(policy.edit(dict(RULE, edit=1000), f), [10000, 0, 10000])
    np.testing.assert_array_equal(policy.edit(dict(RULE, edit=-.00025), f), [-2, 0, -2])


def test_expression_arithmetic_sign_dispersion_and_safe_division():
    f = np.ones((2, 3, 2), dtype=np.int64)
    with np.errstate(all="raise"):
        for divisor in (0, .999e-9, -.999e-9):
            np.testing.assert_array_equal(policy.edit(dict(RULE, edit=["div", 1, divisor]), f), [0]*3)
        assert policy.edit(dict(RULE, edit=["div", 1, -1e-9]), f).tolist() == [-10000]*3
    expr = ["pos", "k", ["min", "k", ["abs", ["neg", .75]]], ["max", -.5, -1]]
    assert policy.edit(dict(RULE, edit=expr), f).tolist() == [-5000, 7500, 7500]
    clipped = ["sub", ["mul", ["mul", 1000, 1000], 1000], ["mul", 1000, 1000]]
    assert policy.edit(dict(RULE, edit=clipped), f).tolist() == [0, 0, 0]
    pairs = np.array([[100000, -100000], [100001, -100000]], dtype=np.int64)
    spec = dict(RULE, trial=["sub", "s", 1], keep=["sub", "t", 1])
    np.testing.assert_array_equal(policy.admit(spec, pairs), [False, True])
    np.testing.assert_array_equal(policy.retain(spec, pairs, pairs[::-1]), [True, False])


def test_size_depth_and_response_limits():
    def balanced(n):
        return 1 if n == 1 else ["add", balanced(n//2), balanced(n-n//2)]

    expr = "a"
    for _ in range(9):
        expr = ["neg", expr]
    allowed = dict(RULE, trial=expr, edit=balanced(24))
    assert policy.parse(response(allowed).ljust(8000)) == allowed
    for program in (dict(RULE, edit=balanced(25)), dict(RULE, trial=["neg", expr])):
        with pytest.raises(ValueError):
            policy.validate(program)
    duplicate = '{"hypothesis":"x",' + response(RULE)[1:]
    inner = json.loads(response(RULE))
    inner["program"] = '{"trial":"a",' + inner["program"][1:]
    for raw in (None, "{", "[]", response(RULE).ljust(8001), duplicate, json.dumps(inner),
                json.dumps(dict(inner, program="{}", falsifier=" "))):
        with pytest.raises(ValueError):
            policy.parse(raw)


@pytest.mark.parametrize("change", [
    {"edit": variable} for variable in ("a", "s", "b", "t", "c", "unknown")
] + [
    {"trial": variable} for variable in ("b", "t", "c", "d", "N")
] + [
    {"keep": "c"}, {"keep": "d"}, {"keep": "__import__"}, {"other": 1},
    {"edit": ["exec", "k"]}, {"edit": ["add", 0]}, {"trial": ["neg", 1, 2]},
    {"trial": ["pos", "a", 1]}, {"trial": [1]}, {"edit": 1001}, {"edit": -1001},
    {"trial": True}, {"trial": float("nan")}, {"trial": float("inf")}, {"keep": {}},
])
def test_reject_unsafe_or_out_of_phase_expressions(change):
    with pytest.raises(ValueError):
        policy.parse(response(RULE | change))


def test_reject_invalid_arrays_and_implicit_broadcasting():
    x, gains = tasks()
    f, obs = x[:, :2], x[:, 2:]
    delta = np.zeros((3, 3), dtype=np.int64)
    pair = gains[:, :2]
    actions = np.arange(3, dtype=np.int64)
    invalid = [
        (policy.apply, (RULE, x.astype(float))), (policy.apply, (RULE, x[:0])),
        (policy.edit, (RULE, x)), (policy.edit, (RULE, -f)),
        (policy.context, (f+SCALE,)), (policy.context, (f.tolist(),)),
        (policy.improvements, (delta+10001, obs)), (policy.improvements, (delta[0], obs)),
        (policy.improvements, (delta, f)), (policy.improvements, (delta.astype(float), obs)),
        (policy.admit, (RULE, pair[:, :1])), (policy.admit, (RULE, pair.astype(np.int32))),
        (policy.admit, (RULE, pair+10*SCALE)), (policy.retain, (RULE, pair, pair[0])),
        (policy.utility, (gains, actions-1)), (policy.utility, (gains, actions+1)),
        (policy.utility, (gains, actions[:1])), (policy.utility, (gains, actions.astype(bool))),
        (policy.utility, (gains-10*SCALE, actions)), (policy.utility, (pair, actions)),
    ]
    for function, args in invalid:
        with pytest.raises(ValueError):
            function(*args)
