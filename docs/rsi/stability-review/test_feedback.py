"""Delayed feedback constraints, independent intervals and synthetic full replay."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch
import json

import feedback
from access import pack, sha
import assess
from check_effects import check_effects
from check_feedback import check_feedback
from test_study import sample, fixture, tracks
import upgrade


class Secondary(TestCase):
    def test_disjoint_screen_and_followup(self):
        rows = [[100,101,102,103] for _ in range(12)]
        prior = feedback.learn(rows,rows,"learned")
        rows[2] = rows[3] = [100,90,102,103]
        revised = feedback.learn(rows,rows,"learned")
        raw = feedback.learn(rows,rows,"raw")
        self.assertEqual(prior[0]["action"], revised[0]["action"])
        self.assertEqual(prior[0]["action"], "reject")
        self.assertEqual(revised[0]["event"], "missed")
        self.assertEqual(revised[0]["next_bias"], ["11","0"])
        self.assertEqual(revised[1]["action"], "accept")
        self.assertEqual(raw[1]["action"], "reject")
        rows[-1] = [0,0,0,800]
        final = feedback.learn(rows,rows,"learned")
        self.assertEqual([v["stack"] for v in revised],[v["stack"] for v in final])

    def test_rotate_followup(self):
        groups = sample(631,2)
        copy = json.loads(pack(groups))
        other, moved = feedback.distort(groups)
        self.assertTrue(0 < moved <= 12)
        self.assertEqual(copy,groups)
        self.assertEqual([g["support"] for g in groups],[g["support"] for g in other])
        def signature(g):
            rows = sum((item["targets"] for item in g), [])
            return [r[:2] for r in rows], sorted([r[0],*r[2:]] for r in rows)
        self.assertEqual(signature(groups),signature(other))

    def test_locked_decisions_and_independent_effects(self):
        with TemporaryDirectory() as td, patch.object(upgrade,"sources",tracks), \
                patch.object(feedback,"sources",tracks), patch.object(assess,"sources",tracks):
            folder = Path(td)
            signature = fixture(folder)
            primary = upgrade.prepare(folder,signature)
            (folder/"decisions.lock").write_bytes(primary)
            held = (folder/"test.json").read_bytes()
            (folder/"test.json").rename(folder/"unseen")
            blind = feedback.lock(folder,signature)
            (folder/"feedback.lock").write_bytes(blind)
            with self.assertRaises(ValueError):
                feedback.score(folder,signature,sha(blind+b" "))
            (folder/"unseen").rename(folder/"test.json")
            secondary = json.loads(feedback.score(folder,signature,sha(blind)))
            parsed = json.loads(blind)["learning"]
            args = json.loads(held), parsed, tracks(), secondary["results"]
            self.assertTrue(check_feedback(*args))
            parsed["title"]["fitted"][0]["paths"]["learned"][2]["bias"][0] = "invalid"
            with self.assertRaises(ValueError):
                check_feedback(*args)
            record = secondary["results"]["title"]["aligned"]
            self.assertEqual(len(record["effects"]),9)
            self.assertEqual(len({s[1] for s in record["loss"].values()}),1)
            self.assertEqual(record["changes"]["raw"][0]["different_path"],0)
            report = json.loads(assess.evaluate(folder,signature,sha(primary)))["results"]
            args = json.loads(held),json.loads(primary)["learning"],tracks(),report
            self.assertTrue(check_effects(*args))
            report["title"]["arms"]["aligned"]["trend"]["g1"]["ci"][0] += 1
            with self.assertRaises(ValueError):
                check_effects(*args)


if __name__ == "__main__":
    main()
