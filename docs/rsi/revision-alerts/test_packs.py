"""Run both interpreters and test the outgoing schema on made-up waves."""
from unittest import TestCase
import json

from test_baselines import artificial, periods, ref
from study_runtime import feedback, audit_policy as p
from source import AREA, encoded, sha
import crosschecks
import matched_values
import prompt_rules
import routing


START = (AREA/"writer.md").read_text(encoding="ascii")
FIRST = feedback.REFERENCE
SECOND = p.Rule.parse(dict(FIRST.export(), probe="0", install="1", restore="2"))
THIRD = p.Rule.parse(dict(FIRST.export(), rank="-56c 3g", probe="17t 4ix", install="-1",
                          restore="1m", update="37e -14w 5y", select="50jj 100ee"))


class Reports(TestCase):
    @classmethod
    def setUpClass(cls):
        report, material = ref.teaching(periods.partition(*artificial())["teaching.local"])
        assert report["admitted"]
        fit, cls.waves, _ = material
        cls.calibration = crosschecks.calibration(fit)
        assert cls.calibration == feedback.information(fit)

    def check(self, arm, rules=(FIRST,), block=2):
        trial = self.waves[len(rules)-1] if rules else None
        proposals = [x.export() if x else None for x in rules]
        older = []
        if len(rules) > 1 and arm != "withheld":
            for n in range(1, len(rules)):
                _, _, summary = matched_values.prepare(START, self.calibration, self.waves[n-1],
                                                       block, arm, rules[:n], older)
                older.append(feedback.compress(summary))
        text, meta, grade = matched_values.prepare(START, self.calibration, trial, block, arm, rules, older)
        result = crosschecks.confirm(text, meta, START, self.calibration, block, arm, proposals, older, trial)
        self.assertEqual(result, grade)
        prompt_rules.validate(text, START, meta, len(rules)+1, arm, proposals)
        return json.loads(text.splitlines()[-1]), meta, text

    def test_shared_and_withheld_have_no_grades(self):
        for arm, history in (("shared", ()), ("withheld", (FIRST, None, SECOND))):
            body, meta, _ = self.check(arm, history)
            self.assertEqual(body["history"], [])
            self.assertIsNone(body["comparison"])
            self.assertIsNone(body["report"])
            self.assertEqual(meta["locations"], [])

    def test_ordinary_matched_and_rotation(self):
        truthful, one, _ = self.check("matched")
        ordinary, two, _ = self.check("ordinary")
        displaced, three, _ = self.check("displaced")
        for key in ("path", "replay"):
            self.assertEqual(one[key], two[key])
            self.assertEqual(two[key], three[key])
        self.assertEqual(dict(truthful, comparison=None), ordinary)
        self.assertEqual(truthful["report"]["positives"], displaced["report"]["positives"])
        self.assertNotEqual(truthful["report"], displaced["report"])

    def test_invalid_slots_and_long_histories(self):
        for arm in ("matched", "displaced"):
            data, _, _ = self.check(arm, (None, SECOND, None, THIRD))
            matched = data["comparison"]["scores"]
            self.assertEqual(len(matched), 4)
            self.assertEqual(matched[1], matched[2])
            self.assertEqual(len(data["history"]), 3)
            self.assertTrue(all("comparison" not in r for r in data["history"]))

    def test_tampering_and_unexpected_fields(self):
        data, meta, text = self.check("matched")
        with self.assertRaises(ValueError):
            prompt_rules.validate(text, START, dict(meta, replay=sha(encoded([]))), 2,
                                  "matched", [FIRST.export()])
        data["comparison"]["scores"][0][2] += 1111
        bad = START+"\n"+encoded(data).decode()
        fresh = dict(meta, comparison=sha(encoded(data["comparison"])))
        with self.assertRaises(ValueError):
            prompt_rules.validate(bad, START, fresh, 2, "matched", [FIRST.export()])
        with self.assertRaises(ValueError):
            crosschecks.confirm(bad, fresh, START, self.calibration, 2, "matched",
                                [FIRST.export()], [], self.waves[0])
        with self.assertRaises(ValueError):
            prompt_rules.validate(START+"\n"+encoded(dict(data, name="extra")).decode(),
                                  START, fresh, 2, "matched", [FIRST.export()])
