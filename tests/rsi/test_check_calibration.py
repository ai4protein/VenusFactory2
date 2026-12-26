"""Synthetic calibration audit fixtures. No real trials, cohort files or scores are required."""
import itertools
import json
import math
from fractions import Fraction

import pytest

from scripts.evidence_lab import check_calibration as check


def policy(params):
    return dict(zip(("gate", "audit", "carry", "penalty"), params, strict=True))


def synthetic_fits():
    fits = []
    for g, c in itertools.product(range(1, 5), check.CHAINS):
        blocks = 2 * (g - 1)
        unchanged = dict(avoided=0., missed=0., gain=0., changed=0., trials=blocks * 2700)
        raw = policy(check.INITIAL)
        calibrated = dict(unchanged, rule=raw)
        if g == 4 and c <= 3:
            calibrated.update(rule=dict(raw, gate=1000), avoided=.01, missed=.005, gain=.005, changed=.05)
        fits.append(dict(gen=g, chain=c, blocks=blocks, current=raw, calibrated=calibrated,
                         simple=dict(unchanged, rule=policy(check.MEAN))))
    return fits


def synthetic_rows():
    return [dict(family=f"F{i}", topic=f"t{i}", domain="DTA", n=100, budget=20, positives=10, parent=3,
                 **{"Chi-Squared": 4, "Log_Likelihood": 2, "Odds_Ratio": 3}) for i in range(6)]


@pytest.mark.parametrize("missing", ["frozen.json", "cohort.json", "results.json"])
def test_all_files_required_before_parsing(tmp_path, missing):
    for name in {"frozen.json", "cohort.json", "results.json"} - {missing}:
        (tmp_path / name).write_bytes(b"invalid JSON must never be parsed")
    with pytest.raises(ValueError, match=missing):
        check.verify(tmp_path)


def test_initial_state_and_no_looser_thresholds():
    fits = synthetic_fits()
    fits[0]["calibrated"]["rule"] = policy((1, 0, 0, 0))
    with pytest.raises(ValueError, match="Spurious"):
        check.plans(fits)
    for changed in [(-1, 0, 0, 0), (1, 10, 0, 0), (1, 0, 2, 0), (1, 0, 0, 3)]:
        fits = synthetic_fits()
        fits[-1]["calibrated"]["rule"] = policy(changed)
        with pytest.raises(ValueError, match="tightening"):
            check.plans(fits)
    with pytest.raises(ValueError, match="additional comparison"):
        check.cost_parts([.1] * 3, set(), {(0, 1)})


def test_training_costs_and_past_blocks_only():
    fits = synthetic_fits()
    fits[-1]["blocks"] += 2
    with pytest.raises(ValueError, match="nonhistorical"):
        check.plans(fits)
    fits = synthetic_fits()
    fits[-1]["simple"]["missed"] = .25
    with pytest.raises(ValueError, match="costs disagree"):
        check.plans(fits)
    with pytest.raises(ValueError, match="six chains"):
        check.plans(synthetic_fits()[:-1])


def test_exact_gate_boundary_and_penalty():
    assert not check.accepted((100, 0, 0, 0), Fraction(1, 100), Fraction(1, 10))
    assert not check.accepted((0, 0, 0, 50), Fraction(3, 100), Fraction(1, 100))
    assert check.accepted((0, 0, 0, -50), Fraction(3, 100), Fraction(-1, 100))


def test_decisions_and_family_deletions_match_brute_force():
    gains = list(map(Fraction, [0, .125, .25, -.125, .5, -.25]))
    observed, choices = check.evaluate(gains, check.INITIAL)
    for index, value in enumerate(observed):
        eligible = [x for i, x in enumerate(gains) if i != index - 1]
        losses = [max(0, -z if x > 0 and y > 0 else z) for x, y, z in itertools.permutations(eligible, 3)]
        assert value == pytest.approx(sum(losses) / len(losses))
    assert len(choices) == 6
    avoided, missed, changed = check.cost_parts(gains, choices, set())
    assert avoided == Fraction(9, 4)
    assert missed == Fraction(7, 4)
    assert changed == 24


def test_equal_family_weight_and_insufficient_family_handling():
    rows = synthetic_rows()
    other = dict(rows[0], topic="extra", positives=5)
    names, values = check.family_changes([*rows, other])
    assert names == sorted({r["family"] for r in rows})
    assert values["Chi-Squared"][0] == Fraction(3, 20)
    assert check.replay(rows[:-1], synthetic_fits())["failure"] == "insufficient_families"
    with pytest.raises(ValueError, match="duplicate topic"):
        check.family_changes([*rows, rows[0]])


def test_complete_three_file_fixture_and_mutation(tmp_path):
    fits, rows = synthetic_fits(), synthetic_rows()
    results = check.replay(rows, fits)
    first, second, third, last = results["generations"]
    assert first["costs"]["changed"] == second["costs"]["changed"] == third["costs"]["changed"] == 0
    assert last["costs"]["changed"] == 3 * math.perm(6, 3)
    assert last["costs"]["missed"] == pytest.approx(10 / 6)
    assert last["costs"]["avoided"] == 0
    assert last["difference"]["raw"]["pp"] == pytest.approx(-10 / 6)
    assert last["difference"]["zero"]["by_chain"] == pytest.approx([-10 / 3] * 3 + [0] * 3)
    assert set(k for k, v in last["difference"].items() if "adjusted" in v) == {"raw", "zero"}
    assert last["omit_method"]["raw"]["Chi-Squared"] == pytest.approx(0)
    assert check.critical(2) == pytest.approx(3.163381449748624, abs=1e-9)
    (tmp_path / "frozen.json").write_text(json.dumps({"fits": fits}))
    (tmp_path / "cohort.json").write_text(json.dumps({"rows": rows}))
    output = tmp_path / "results.json"
    output.write_text(json.dumps(results))
    audit = check.verify(tmp_path)
    assert audit["G0_initial_regret_pp"] == pytest.approx(0)
    assert audit["G4_calibrated_regret_pp"] == pytest.approx(10 / 6)
    parts = audit["regret_components_pp"]
    assert parts["G0"] == {"harmful_admission": 0, "missed_gain": 0}
    assert parts["G4_calibrated"]["missed_gain"] == pytest.approx(10 / 6)
    last["difference"]["zero"]["by_chain"][2] += .01
    output.write_text(json.dumps(results))
    with pytest.raises(ValueError, match="by_chain/2"):
        check.verify(tmp_path)
