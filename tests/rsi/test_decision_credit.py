"""Isolation, error direction and temporal constraints for Scientist decision learning."""
from dataclasses import replace

import pytest

from scripts.evidence_lab import decisions as exp

credit = exp.credit


def effect(gain=0.1, year=2013, *, changed=False):
    return {"year": year, "gain": gain, "se": 0.1, "previous": "words",
            "selected": "field" if changed else "words"}


def example(action, gain):
    return dict(decision=action, gate=effect(changed=True), audit=effect(year=2014), feedback=effect(gain, 2015))


@pytest.mark.parametrize("action,gain,label,gate,audit", [
    ("accept", -0.1, "false_accept", -1, -1),
    ("reject", 0.1, "false_reject", 1, 0),
    ("rollback", 0.1, "false_rollback", 0, 1),
    ("reject", -0.1, "correct", 0, 0),
    ("rollback", -0.1, "correct", 0, 0),
    ("accept", 0.1, "correct", 0, 0),
    ("reject", 0, "tie", 0, 0),
    ("accept", -1e-13, "tie", 0, 0),
    ("failed", 1, "failed", 0, 0),
])
def test_updates_address_the_stage_responsible(action, gain, label, gate, audit):
    trial = example(action, gain)
    assert credit.classify(action, trial["feedback"]) == label
    old = credit.initial()
    new = credit.update(old, [trial], before=2016)
    step = 0.5 * abs(credit.signal(trial["feedback"])) / (2 * max(1, abs(gate) + abs(audit)))
    assert new["gate"] == pytest.approx([gate*step, 0, gate*step])
    assert new["audit"] == pytest.approx([audit*step, audit*step, 0])
    assert old == credit.initial()


@pytest.mark.parametrize("action", ["accept", "reject", "rollback"])
def test_changes_real_decisions(action):
    old = credit.initial()
    gate = effect(-0.001 if action == "reject" else 0.001, changed=True)
    audit = effect(-0.001 if action == "rollback" else 0.001)
    assert credit.decide(old, exp.engine.FOUNDER, gate, audit) == action
    new = credit.update(old, [example(action, -0.3 if action == "accept" else 0.3)], before=2016)
    result = credit.decide(new, exp.engine.FOUNDER, gate, audit)
    assert result == ("reject" if action == "accept" else "accept")


def test_no_positive_evidence_and_large_harm_are_protected():
    high = {"gate": [0.35]*3, "audit": [0.35]*3}
    assert credit.decide(high, exp.engine.FOUNDER, effect(0), effect(0)) == "rollback"
    assert credit.decide(high, exp.engine.FOUNDER, effect(-0.2), effect()) == "reject"
    assert credit.decide(high, exp.engine.FOUNDER, effect(), effect(-0.2)) == "rollback"
    for s in high:
        assert credit.correction(high, s, effect()) == 0.35


def test_batch_has_no_order_dependence_and_no_future_data():
    trials = [example("reject", 0.3), example("accept", -0.2), example("rollback", 0.1),
              example("accept", 0.4)]
    old = credit.initial()
    with pytest.raises(ValueError, match="matured"):
        credit.update(old, trials, before=2015)
    expected = credit.update(old, trials, before=2016)
    assert expected == credit.update(old, trials[::-1] + [{"decision": "failed"}], before=2016)
    for k, v in credit.update(old, trials * 5, before=2016).items():
        assert v == pytest.approx(expected[k])
    for _ in range(100):
        old = credit.update(old, trials[:1], before=2016)
    assert max(old["gate"]) == 0.35
    assert credit.correction(old, "gate", effect(changed=True)) == 0.35


def test_invalid_numbers_and_actions_fail_closed():
    for bad in (float("inf"), float("nan")):
        with pytest.raises(ValueError):
            credit.classify("accept", effect(bad))
    with pytest.raises(ValueError):
        credit.classify("miss", effect())
    with pytest.raises(ValueError):
        credit.signal(dict(effect(), se=-0.1))


def test_schedule_and_blinding():
    assert len(set(s for g in range(1, 5) for s, _, _ in exp.jobs(g))) == 84
    assert len(set(s for s, _, _ in exp.jobs(1, True))) == 12
    assert len(set(y for triple in exp.SCHEDULE for y in triple)) == 12
    assert all(max(t) < min(u) for t, u in zip(exp.SCHEDULE, exp.SCHEDULE[1:]))
    for g in range(2, 5):
        batch = list(exp.jobs(g))
        assert sum(a == "learning" for s, t, a in batch[::2]) == 6
    task = exp.series()[0]
    rows = [exp.engine.Article(str(i), y, "test", str(i), i+1, 0, 1, i % 2)
            for i, y in enumerate(range(2011, 2026))]
    p = exp.question(rows, task, [], False)
    assert p == exp.question([replace(r, label=1-r.label) if r.year >= 2013 else r for r in rows], task, [], False)
    trial = dict(example("reject", 0.1), hypothesis="a", proposed=exp.engine.FOUNDER,
                 active=exp.engine.FOUNDER, mistake="false_reject")
    assert "false_reject" in exp.question(rows, task, [trial], False)
    trial["feedback"]["year"] = 2016
    with pytest.raises(ValueError, match="Future"):
        exp.question(rows, task, [trial], False)


def test_open_reservation_cannot_be_spent_twice(tmp_path):
    (tmp_path / "calls").mkdir()
    (tmp_path / "calls/t.pending").touch()
    row = exp.engine.Article("1", 2011, "test", "j", 1, 0, 1, 0)
    with pytest.raises(ValueError, match="Interrupted"):
        exp.request(tmp_path, "t", exp.series()[0], [], False, [row], lambda *a: pytest.fail())
