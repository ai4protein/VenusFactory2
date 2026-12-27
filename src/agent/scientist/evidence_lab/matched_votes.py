"""Offline matched evaluation of submitted bibliographic decision rules.

A ballot contains only early observations and committed votes. Releasing the
last two returns enables delayed feedback even for a rejected proposal.
No method installs a rule or changes the active Scientist policy.
"""
from dataclasses import dataclass
from typing import Mapping

import numpy as np

from . import salience


def _pair(values):
    values = tuple(values)
    if len(values) != 2 or any(type(v) is not int or abs(v) > 10 * salience.SCALE for v in values):
        raise ValueError("Expected two integer gains in billionths")
    return values


def _name(value):
    if type(value) is not str or not value.strip():
        raise ValueError("Missing decision identity")
    return value


@dataclass(frozen=True)
class Ballot:
    key: str
    a: tuple[int, int]
    b: tuple[int, int]
    votes: tuple[tuple[str, str], ...]

    def __post_init__(self):
        _name(self.key)
        if type(self.a) is not tuple or type(self.b) is not tuple:
            raise ValueError("Early observations must be immutable")
        _pair(self.a)
        _pair(self.b)
        if type(self.votes) is not tuple or not self.votes or any(
            type(item) is not tuple or len(item) != 2 or item[1] not in ("R","W","A")
            for item in self.votes
        ) or len({_name(item[0]) for item in self.votes}) != len(self.votes):
            raise ValueError("Need distinct judges with valid actions")


def vote(key, judges: Mapping, admission, continuation):
    """Every supplied judge faces the same evidence without terminal values."""
    a, b = _pair(admission), _pair(continuation)
    decisions = []
    for name, program in judges.items():
        trial = bool(salience.admit(program, np.asarray(a, dtype=np.int64)))
        act = "R"
        if trial:
            keep = salience.retain(program, np.asarray(a, dtype=np.int64), np.asarray(b, dtype=np.int64))
            act = "A" if bool(keep) else "W"
        decisions.append((name, act))
    return Ballot(key, a, b, tuple(decisions))


def mistake(action, terminal):
    """Strict terminal-sign error. A zero return is a tie for all actions."""
    c = sum(_pair(terminal))
    if action not in ("R","W","A"):
        raise ValueError("Unknown vote")
    return (action != "A" and c > 0) or (action == "A" and c < 0)


def release(ballots, outcomes):
    """Join by challenge identity and score in quarter-billionths of loss."""
    ballots = tuple(ballots)
    if not ballots or any(not isinstance(row, Ballot) for row in ballots):
        raise ValueError("Missing ballots")
    if len(ballots) != len(outcomes) or {row.key for row in ballots} != set(outcomes):
        raise ValueError("Outcome binding")
    expected = {name for name,_ in ballots[0].votes}
    report = {}
    for row in ballots:
        if {name for name,_ in row.votes} != expected:
            raise ValueError("Missing judge on a matched decision")
        final = _pair(outcomes[row.key])
        b, c = sum(row.b), sum(final)
        pay = {"R": 0, "W": b, "A": b+c}
        best = max(pay.values())
        report[row.key] = {
            name: dict(action=act, wrong=mistake(act, final), value=pay[act], regret=best-pay[act])
            for name, act in row.votes
        }
    return report
