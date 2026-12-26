"""Independent scalar checks of the numerical judge and its prompt information boundary."""
from collections import Counter, defaultdict
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
import json

import numpy as np
import pytest

from agent.scientist.evidence_lab import sibling as judge
from scripts.evidence_lab import sibling_prompt as prompts


NEVER = {"trial": [0] * 6, "keep": [0] * 7}
MIX = {"trial": [-17, 13, 5, -7, 3, 11], "keep": [31, -19, 100, -100, 6, -3, 9]}


def response(**changes):
    fields = dict(hypothesis="H", rationale="R", falsifier="F", program=json.dumps(MIX))
    return json.dumps({**fields, **changes})


def test_strict_response_and_nested_keys():
    raw = response()
    assert judge.parse(raw.ljust(8000)) == MIX
    for bad in (raw.ljust(8001), raw.encode(), "[]", "{}", raw + "\n{}",
                response(extra="x"), response(hypothesis=" "), response(rationale=1),
                response(program=MIX), response(program="not JSON"),
                '{"program":"{}",' + raw[1:],
                response(program='{"trial":[],' + json.dumps(MIX)[1:])):
        with pytest.raises(ValueError):
            judge.parse(bad)


def test_only_bounded_integer_vectors_and_nonnegative_option():
    assert judge.validate(dict(trial=[-100] * 4 + [100, 0], keep=[-100] * 7))
    for name, n in (("trial", 6), ("keep", 7)):
        values = [[0] * (n - 1), [0] * (n + 1), (0,) * n]
        values.extend([[x] + [0] * (n - 1) for x in (True, 1.0, "1", None, -101, 101)])
        if name == "trial":
            values += [[0, 0, 0, 0, -1, 0], [0, 0, 0, 0, 0, -1]]
        for value in values:
            with pytest.raises(ValueError):
                judge.validate({**MIX, name: value})
    for bad in (None, {"trial": MIX["trial"]}, dict(MIX, code="x")):
        with pytest.raises(ValueError):
            judge.validate(bad)


def scalar(rule, row, option=True):
    """Use arithmetic means in original units and unbounded sign products."""
    h, x, y, m, n, c, d = map(int, row)
    h = Fraction(h, 40)
    a, b = Fraction(x + y, 2), Fraction(m + n, 2)
    first = [h, a, h if h*a < 0 else 0, a if x*y > 0 else 0,
             Fraction(abs(x-y), 2) if option else 0, abs(h-a) if option else 0]
    second = [h, a, b, h if h*(a+b) < 0 else 0, a if x*y > 0 else 0,
              b if m*n > 0 else 0, a+b if a*b > 0 else 0]
    enter = sum(i*j for i, j in zip(first, rule["trial"], strict=True)) > 0
    score = sum(i*j for i, j in zip(second, rule["keep"], strict=True))
    act = (2 if score > 0 else 1) if enter else 0
    values = (0, m+n, m+n+c+d)
    return act, score*40, values[act], max(values)-values[act]


@pytest.mark.parametrize("rule", [MIX, judge.POOLED, judge.PRIOR, judge.FIXED, NEVER])
def test_scalar_equivalence_swap_and_unseen_terminal_data(rule):
    rng = np.random.default_rng(2908)
    rows = rng.choice(np.array([-10**12, -1, 0, 1, 10**12], np.int64), (3, 77, 7))
    for option in (False, True):
        expected = [scalar(rule, r, option) for r in rows.reshape(-1, 7)]
        act = judge.decide(rule, rows, option=option)
        score = judge.retention(rule, rows[..., :5])
        got = (act, score, judge.gains(rows, act), judge.regret(rows, act))
        for arr, ref in zip(got, zip(*expected), strict=True):
            assert arr.dtype == np.int64 and arr.shape == (3, 77)
            assert list(arr.flat) == list(ref)
        reverse = judge.decide(rule, -rows, option=option)
        np.testing.assert_array_equal(judge.retention(rule, -rows[..., :5]), -score)
        assert not ((act == 2) & (reverse == 2)).any()
        altered = rows.copy()
        altered[..., 5:] *= -1
        np.testing.assert_array_equal(judge.decide(rule, altered, option=option), act)
        altered[..., 3:5] *= -1
        assert np.array_equal(judge.decide(rule, altered, option=option) > 0, act > 0)


def test_strict_zero_and_option_can_trigger_a_reversible_trial():
    rule = dict(judge.FIXED, trial=[0, 1, 0, 0, 1, 0])
    rows = np.array([[0, -2, 1, 1, 0, 7, 9], [0, 1, -2, 1, 1, -3, 0],
                     [0, 0, 0, 4, 4, 4, 4], [0, -2, 0, 1, 2, 0, 0]], np.int64)
    assert judge.decide(rule, rows, option=False).tolist() == [0, 0, 0, 0]
    assert judge.decide(rule, rows).tolist() == [1, 2, 0, 0]
    # A reversible trial can be useful in either direction, even when retention ties.
    assert judge.decide(rule, -rows)[0] == 1


def test_reject_bad_numeric_inputs():
    good = np.zeros((4, 7), np.int64)
    for bad in (good.tolist(), good[:0], good[:, :6], good.astype(float),
                good.astype(np.int32), good + (10**12+1), good - (10**12+1)):
        with pytest.raises(ValueError):
            judge.decide(MIX, bad)
    for bad in (np.zeros((4, 1), np.int64), np.zeros(4, bool),
                np.full(4, -1, np.int64), np.full(4, 3, np.int64)):
        with pytest.raises(ValueError):
            judge.gains(good, bad)


@pytest.mark.parametrize("a,b,outcome", [(0, 2, "R"), (2, -2, "W"), (2, -1, "A")])
def test_incumbent_controls_installation_and_c_only_changes_payoff(a, b, outcome):
    # FIXED retains the first offer in every packet. NEVER always refuses it.
    # Set its terminal payoff so that the exact improvement is our chosen vector.
    rows = np.zeros((8, 48, 7), np.int64)
    rows[:, 0, 1] = 1
    for c in (-1000, 1000):
        diff = [-10, 6, a, 0, b, 0, c, c]
        rows[:, 0, 5] = -np.array(diff)
        installed = NEVER if outcome == "A" else judge.FIXED
        assert judge.install(judge.FIXED, NEVER, rows) == (installed, outcome, diff)
        assert judge.install(judge.FIXED, None, rows) == (judge.FIXED, "failed", [0] * 8)
    with pytest.raises(ValueError):
        judge.install(judge.FIXED, NEVER, rows[:-1])


def packets():
    rows = np.zeros((8, 48, 7), np.int64)
    missing = np.zeros(48, bool)
    missing[[0, 47]] = True
    for p in range(8):
        for i in range(1, 47):
            h = 1 if i % 2 else -1
            a = -1 if i <= 18 else 2
            b = (2 if i % 3 else -1) if i <= 18 or i > 34 else -2
            tag = 50*p+i
            rows[p, i] = [h, a, 0, b, 0, h*tag, h*(tag+1)]
    return rows*3600, missing


def fixed_table(rows, missing):
    # Match the printed bp values using exact rationals, including half ties.
    entries = defaultdict(list)
    for packet in rows:
        for i, row in enumerate(packet):
            if missing[i]:
                continue
            h, x, y, m, n, u, v = map(int, row)
            a, b, c = x+y, m+n, u+v
            code = "R" if a <= 0 else "W" if a+b <= 0 else "A"
            key = code + "".join("1" if z > 0 else "0" for z in (h, a, b))
            mistake = c < 0 if code == "A" else c > 0
            delta = {"R": b + (c if a+b > 0 else 0), "W": c, "A": -c}[code]
            entries[key].append((int(mistake), b, c, delta))
    result = []
    for code in "RWA":
        for j in range(8):
            key = code + format(j, "03b")
            cell = entries[key]
            n = len(cell)
            sums = [sum(z[k] for z in cell) for k in range(4)]
            means = [round(Fraction(v, 7200*n)) if n else 0 for v in sums[1:]]
            result.append(f"{key} {n:03d} {sums[0]:03d} " + " ".join(f"{v:+06d}" for v in means))
    return "\n".join(result)


def test_permutation_preserves_packet_action_failed_columns_and_total_errors():
    rows, missing = packets()
    original = rows.copy()
    args = (judge.FIXED, rows, missing, "seed", 5, 2)
    real, actions, base = prompts.binding(*args, False)
    mixed, again, counts = prompts.binding(*args, True)
    assert base == dict(moved=0, changed=0)
    assert counts == dict(moved=368, changed=368)
    assert np.array_equal(actions, again) and np.array_equal(real, original)
    assert np.array_equal(mixed[..., :5], rows[..., :5]) and not mixed[:, missing].any()
    for p in range(8):
        for code in range(3):
            ids = [i for i in range(48) if not missing[i] and actions[p, i] == code]
            order = sorted(ids, key=lambda i: sha256(f"sibling|seed|5|2|{p}|{code}|{i}".encode()).digest())
            source = order[1:] + order[:1]
            assert np.array_equal(mixed[p, order, 5:], rows[p, source, 5:])
            def signs(batch):
                return Counter(np.sign(batch[p, ids, 5:].sum(axis=-1)))
            assert signs(mixed) == signs(real)
    for flag, assigned, count in [(False, real, base), (True, mixed, counts)]:
        assert prompts.table(*args, flag) == (fixed_table(assigned, missing), count)
    assert np.array_equal(rows, original)


def test_singletons_and_tied_terminal_evidence_are_not_changed():
    rows, missing = packets()
    rows[..., 5:] = 0
    missing[20:35] = True  # one W remains
    rows[:, missing] = 0
    mixed, _, counts = prompts.binding(judge.FIXED, rows, missing, "seed", 1, 2, True)
    assert np.array_equal(rows, mixed)
    assert counts == dict(moved=8*30, changed=0)
    for bad in (missing[:-1], missing.astype(np.int64), np.ones(48, bool)):
        with pytest.raises(ValueError):
            prompts.binding(judge.FIXED, rows, bad, "seed", 1, 2, True)


def test_allocation_shares_initial_call_and_isolates_history():
    rows, missing = packets()
    paths = range(1, 13)
    histories = {f"{p}-{arm}": [] for p in paths for arm in ("true", "sham", "local")}
    jobs, meta = prompts.allocation("seed", 1, histories, {}, None)
    assert len(jobs) == 12 and len(meta) == 36
    assert all(m["parent"] == judge.POOLED for m in meta.values())
    canary = "TEXT_MUST_STAY_OUT_OF_CONTEXT"
    for history in histories.values():
        history.append(dict(retained=judge.FIXED, rationale=canary, error=canary))
    data = {p: [rows, None, None] for p in paths}
    frozen = deepcopy(histories)
    jobs, meta = prompts.allocation("seed", 2, histories, data, lambda archive: {2: missing}[archive])
    assert histories == frozen
    assert all(m["parent"] == judge.FIXED for m in meta.values())
    for p in paths:
        true, sham, local = [meta[f"{p}-{a}"] for a in ("true", "sham", "local")]
        assert sham == local and true["slot"] != sham["slot"]
        correct, shifted = jobs[true["slot"]], jobs[sham["slot"]]
        assert correct != shifted and len(correct.encode()) == len(shifted.encode())
        prefix = prompts.INSTRUCTION + json.dumps(
            dict(path=p, generation=2, current=judge.FIXED), sort_keys=True, separators=(",", ":")) + "\n"
        assert correct == prefix + fixed_table(rows, missing)
        assert shifted.startswith(prefix) and canary not in shifted
    # Only the local control remains paired to the true parent after divergence.
    for k, hist in histories.items():
        rule = {"true": MIX, "local": NEVER, "sham": judge.PRIOR}[k.split("-")[1]]
        hist.append(dict(retained=rule, proposal=canary, raw=canary))
    data = {p: [None, rows, None] for p in paths}
    jobs, meta = prompts.allocation("seed", 3, histories, data, lambda archive: {3: missing}[archive])
    for p in paths:
        true, sham, local = [meta[f"{p}-{a}"] for a in ("true", "sham", "local")]
        assert true["parent"] == local["parent"] == MIX
        assert sham["parent"] == judge.PRIOR
        assert len(jobs[true["slot"]]) == len(jobs[local["slot"]])
    assert all(canary not in text for text in jobs.values())
