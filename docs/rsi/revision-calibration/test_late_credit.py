"""Synthetic program histories only. No replay or data access."""

from hashlib import sha256
import json
import unittest

from late_credit import summarize


def example(start=1.0, middle=0.5, last=1.25):
    paths, events, reports = [], [], []
    for line in range(3):
        for arm in ("linked", "reassigned", "uninformed"):
            root, installed, offered = [dict(mix=i, gate="v") for i in (1, 2, 3)]
            versions = [root, installed, installed, root, root]
            ids = [sha256(json.dumps(p, separators=(",", ":"), sort_keys=True).encode()).hexdigest()
                   for p in versions]
            choices, changes = [], []
            audit = None
            for g, move in enumerate(("install", "keep", "restore", "keep"), 1):
                events.append(dict(case=f"revision-{line}-{arm}-{g}", review=audit))
                metric = "adoption" if g == 2 else "yield"
                code = installed if g == 1 else offered
                rule = dict(move=move, prediction=metric, program=code)
                choices.append(dict(status="valid", rule=rule))
                if g == 1:
                    options = dict(keep=start, install=middle)
                    values = dict(keep=1, install=0.5)
                elif g in (2, 3):
                    options = dict(keep=middle, install=last, restore=start)
                    values = (dict(keep=0.5, install=0.49, restore=0.8) if g == 2 else
                              dict(keep=1.1, install=1.2, restore=1.0))
                else:
                    options = dict(keep=start, install=last)
                    values = {}
                review = {k: [v, 0.1 if k == "install" else 0.2, 0, 0, 0.2]
                          for k, v in values.items()}
                audit = dict(choice=move, prediction=metric, options=review)
                forecast = -0.1 if g == 2 else options["install"] - options["keep"]
                delta = options[move] - options["keep"]
                gap = max(options.values()) - options[move]
                changes.append(dict(move=move, prediction=metric, options=options,
                                    change=delta, lost_to_best=gap, distinct_proposal=True,
                                    predicted_gain=forecast, prediction_met=forecast > 0,
                                    mistaken=gap > 0 if move == "keep" else delta < 0))
            paths.append(dict(line=line, arm=arm, programs=versions, decisions=choices))
            reports.append(dict(line=line, arm=arm, policies=ids, changes=changes))
    return dict(lines=paths), events, dict(lines=reports)


class FollowUp(unittest.TestCase):
    def test_delayed_pairing_and_alternatives(self):
        inputs = example()
        summary = summarize(*inputs)
        self.assertEqual(summary, json.loads(json.dumps(summary, allow_nan=False)))
        inputs[1].reverse()
        inputs[2]["lines"].reverse()
        self.assertEqual(summary, summarize(*inputs))
        early = summary["linked"]["early"]
        self.assertEqual(early["slots"], 9)
        self.assertEqual(early["exposure"], {"informed_valid": 9})
        self.assertEqual(summary["uninformed"]["early"]["exposure"], {"withheld": 9})
        self.assertEqual(summary["reassigned"]["early"], early)
        self.assertEqual(early["moves"]["install"]["decision_loss_twice_before_valid"], 3)
        blind = summary["uninformed"]["early"]["moves"]["install"]
        self.assertEqual(blind["decision_loss_twice"], 3)
        self.assertNotIn("decision_loss_before_valid", blind)
        keep = early["moves"]["keep"]
        self.assertEqual(keep["decision_loss_twice"], 3)
        self.assertEqual(keep["twice_missed_restore"], 3)
        self.assertEqual(keep["cal_missed_install"], 3)
        self.assertNotIn("dev_missed_install", keep)
        self.assertEqual(keep["prediction_dev_gain"], 3)
        self.assertEqual(keep["prediction_oppose"], 3)
        restore = early["moves"]["restore"]
        self.assertEqual(restore["decision_dev_loss"], 3)
        # Restoring improved on keeping, but left a better offer unused.
        self.assertEqual(restore["decision_cal_gain"], 3)
        self.assertEqual(restore["decision_oppose"], 3)
        end = summary["linked"]["steps"]["4"]
        self.assertEqual(end["exposure"], {"no_later_wave": 3})
        self.assertEqual(end["moves"]["keep"]["decision_cal_loss"], 3)
        self.assertNotIn("decision_dev_loss", end["moves"]["keep"])
        self.assertNotIn("decision_unresolved", end["moves"]["keep"])

    def test_restore_mistake_and_roundoff(self):
        inputs = example(0.4, 0.7)
        inputs[1][1]["review"]["options"]["install"][0] = 0.99999
        inputs[1][13]["review"]["options"]["install"][0] = 1.00001
        inputs[1][25]["review"]["options"]["install"][0] = 0.99998
        moves = summarize(*inputs)["linked"]["early"]["moves"]
        self.assertEqual(moves["install"]["decision_dev_uncertain"], 2)
        self.assertEqual(moves["install"]["decision_unresolved"], 2)
        self.assertEqual(moves["install"]["decision_oppose"], 1)
        self.assertEqual(moves["restore"]["decision_loss_twice"], 3)
        # Both keeps have losses but there is no common better alternative.
        self.assertEqual(moves["keep"]["decision_loss_twice"], 3)
        self.assertNotIn("twice_missed_restore", moves["keep"])
        self.assertNotIn("twice_missed_install", moves["keep"])

    def test_invalid_call_and_missing_followup(self):
        for reason in ("invalid_expression", "failed_delivery"):
            paths, events, results = example()
            paths["lines"][0]["decisions"][1] = dict(status=reason, rule=None)
            results["lines"][0]["changes"][1] = dict(status=reason)
            with self.assertRaises(ValueError):
                summarize(paths, events, results)
            events[2]["review"] = None
            steps = summarize(paths, events, results)["linked"]["steps"]
            self.assertEqual(steps["1"]["exposure"]["next_" + reason], 1)
            self.assertEqual(steps["1"]["moves"]["install"]["decision_loss_before_valid"], 2)
            self.assertEqual(steps["2"]["status"], {reason: 1, "valid": 2})
            self.assertEqual(steps["2"]["moves"]["keep"]["choices"], 2)
            self.assertEqual(steps["3"]["moves"]["restore"]["choices"], 3)

    def test_duplicate_and_tie(self):
        paths, events, results = example(middle=1)
        row = paths["lines"][0]
        row["decisions"][3]["rule"]["program"] = row["programs"][0]
        results["lines"][0]["changes"][3].update(
            options=dict(keep=1, install=1), distinct_proposal=False, predicted_gain=0,
            prediction_met=False, lost_to_best=0, mistaken=False)
        steps = summarize(paths, events, results)["linked"]["steps"]
        self.assertEqual(steps["4"]["moves"]["duplicate_keep"]["choices"], 1)
        self.assertEqual(steps["4"]["moves"]["keep"]["choices"], 2)
        self.assertEqual(steps["1"]["moves"]["install"]["decision_cal_tie"], 3)

    def test_disallow_misalignment(self):
        for corrupt in (
            lambda p, e, r: e.pop(),
            lambda p, e, r: e[1].update(case=e[2]["case"]),
            lambda p, e, r: e[0].update(review=e[1]["review"]),
            lambda p, e, r: e[2].update(review=None),
            lambda p, e, r: e[2]["review"].update(choice="install"),
            lambda p, e, r: e[3]["review"]["options"].pop("restore"),
            lambda p, e, r: e[1]["review"]["options"]["keep"].__setitem__(0, 0.000001),
            lambda p, e, r: r["changes"][1].update(move="install"),
            lambda p, e, r: r["changes"][2].update(mistaken=True),
            lambda p, e, r: r["changes"][1].update(prediction="yield"),
            lambda p, e, r: r["policies"].reverse() or r["policies"].pop(),
            lambda p, e, r: p["decisions"][0]["rule"].update(program={"mix": 9}),
        ):
            paths, events, reports = example()
            corrupt(paths["lines"][0], events, reports["lines"][0])
            with self.subTest(corrupt=corrupt), self.assertRaises(ValueError):
                summarize(paths, events, reports)


if __name__ == "__main__":
    unittest.main()
