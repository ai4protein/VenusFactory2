"""Fake calendars with test outcomes kept out of both interpreters."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from source import SUBJECTS, encoded
from test_baselines import artificial, periods, ref, schema
import alert_inputs as inputs
import alert_paths
import alert_ledger as ledger
import routing
from test_access_oracle import draft


def example():
    roster, papers = artificial()
    limits = schema.allocate(periods.parse(roster["metadata"]))[1]["evaluation"]
    pieces = periods.partition(roster, papers)
    teaching = pieces["teaching.local"]
    report, (_, _, model) = ref.teaching(teaching)
    assert report["admitted"]
    return pieces["support.local"], inputs.teaching_ids(teaching), model, limits


def invented():
    rng = Random(3659)
    attempts = []
    for g in routing.ROUNDS:
        for group in routing.groups(g):
            for case in group:
                invalid = len(attempts) % 21 == 0 or case.startswith("alert36-03-matched")
                attempts.append(dict(case=case, status="invalid_expression" if invalid else "valid",
                                     rule=None if invalid else draft(rng).export()))
    return attempts


class Replay(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parts = example()
        cls.test = inputs.subjects(*cls.parts)
        cls.attempts = invented()
        cls.cases = (cls.test[0], cls.test[300])

    def test_later_can_never_be_observed(self):
        support, train, model, counts = deepcopy(self.parts)
        key = self.cases[0].key
        support["dates"][key] = []
        with patch.object(periods, "flag", side_effect=AssertionError):
            self.assertRaises(ValueError, inputs.subjects, support, train, model, counts)
        support["dates"].pop(key)
        self.assertRaises(ValueError, inputs.subjects, support, train | {key}, model, counts)
        self.assertEqual(len(self.test), 600)

    def test_order_of_observations(self):
        support, train, model, counts = deepcopy(self.parts)
        support["groups"][SUBJECTS[0]][0][1].reverse()
        self.assertRaises(ValueError, inputs.subjects, support, train, model, counts)

    def test_fallback_and_tampering(self):
        active, alternate = alert_paths.histories(self.attempts)
        case = self.cases[0]
        field = "alert36-03-matched-5"
        row = alert_paths.project(case, {field: active[field]})
        backup = {field: alternate[field]}
        alert_paths.verify(case, backup, row)
        with self.assertRaises(ValueError):
            alert_paths.verify(replace(case, period=2), backup, row)
        for name in ("K", "J", "E"):
            other = deepcopy(row)
            other["programs"][field]["forecasts"][name] += 1
            self.assertRaises(ValueError, alert_paths.verify, case, backup, other)
        row["programs"][field]["patterns"][0] += 1
        self.assertRaises(ValueError, alert_paths.verify, case, backup, row)
        self.assertRaises(ValueError, alert_paths.histories, self.attempts[::-1])

    def test_closed_prediction_file(self):
        with TemporaryDirectory() as folder:
            path = Path(folder).resolve()/"projection"
            first = ledger.freeze(path, self.cases, self.attempts, create=True)
            again = ledger.freeze(path, self.cases, self.attempts, create=False)
            self.assertEqual(first, again)
            self.assertEqual(first["by_field"][SUBJECTS[0]]["patterns"], 2448)
            with self.assertRaises(ValueError):
                ledger.freeze(path, self.cases, self.attempts, create=True)
            self.assertNotIn(self.cases[0].key.encode(), path.read_bytes())
            data = list(ledger.previous.stream(path))
            raw = data[0][0]
            raw["index"] = 1
            path.write_bytes(encoded(raw)+data[1][1])
            self.assertRaises(ValueError, ledger.freeze, path, self.cases, self.attempts, create=False)
