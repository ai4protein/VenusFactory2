"""Synthetic full-path and tamper checks without network or prior outcome data."""
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch
import json

import assess
import forecast
import upgrade
from access import pack, sha


def sample(seed, size):
    rng = Random(seed)
    def rows(n):
        return [[rng.randrange(4) for _ in range(4)] for i in range(n)]
    return [dict(support=rows(4), targets=rows(6)) for _ in range(size)]


def tracks():
    def rule(a,b):
        return pack(dict(entry=a,keep=b))
    programs = (rule("u","trial_delta"),rule("avg","under"),
                rule(["add","u","last"],0),rule(1,1))
    return {(a,i):(programs,programs) for a in forecast.ARMS for i in range(3)}


def fixture(folder):
    def save(name, data):
        blob = pack(data)
        (folder/name).write_bytes(blob)
        return sha(blob)
    return save("split.lock",dict(
        flow=save("flow.json",dict(pin=upgrade.pin(),
            allocation=dict(tasks=["title"], groups_per_task=32, outlets=320))),
        development=save("development.json",dict(title=sample(1,12))),
        test=save("test.json",dict(title=sample(2,20)))))


class Study(TestCase):
    def test_shift_preserves_prefix_outcome_pairs_and_support(self):
        groups = sample(8,12)
        other, info = upgrade.shift(groups)
        self.assertEqual(info["total"],72)
        self.assertGreater(info["changed_outcome"],0)
        for v,w in zip(groups,other,strict=True):
            self.assertEqual(v["support"],w["support"])
            self.assertEqual([r[:2] for r in v["targets"]],[r[:2] for r in w["targets"]])
        for batch in range(3):
            def rows(data):
                return sorted((r[0],r[2],r[3]) for item in data[batch*4:batch*4+4]
                              for r in item["targets"])
            self.assertEqual(rows(groups),rows(other))

    def test_reset_and_forced_vote(self):
        # h2 affects only the path costs, even under refusal.
        g = sample(37,1)[0]
        p = pack(dict(entry=["sub","u","avg"],keep=["add","last","trial_delta"]))
        first = forecast.forecast(p,pack(g))
        for row in g["targets"]:
            row[3] = 3-row[3]
        second = forecast.forecast(p,pack(g))
        for a,b in zip(first,second,strict=True):
            self.assertEqual(a[:2],b[:2])
            self.assertNotEqual(a[2],b[2])
        for row in g["targets"]:
            row[2] = 3-row[2]
        third = forecast.forecast(p,pack(g))
        self.assertEqual([x[0] for x in first],[x[0] for x in third])

    def test_unit_conversion_and_baselines(self):
        for group in sample(16,5):
            for p,ref in zip((dict(entry=0,keep=0),dict(entry=1,keep=1),
                             dict(entry="u",keep="trial_delta")),forecast.baselines(group),strict=True):
                for m in forecast.MODES:
                    self.assertEqual(forecast.loss(pack(p),pack(group),m),ref)

    def test_reproducible_development_and_no_test_open_after_tamper(self):
        with TemporaryDirectory() as td, patch.object(upgrade,"sources",tracks):
            root = Path(td)
            pin = fixture(root)
            path = root/"test.json"
            path.rename(root/"blind")
            decisions = upgrade.prepare(root,pin)
            path = root/"decisions.lock"
            path.write_bytes(decisions+b" ")
            with self.assertRaises(ValueError):
                assess.evaluate(root,pin,sha(path.read_bytes()))
            path.write_bytes(decisions)
            with self.assertRaises(ValueError):
                assess.evaluate(root,pin,sha(decisions+b" "))

    def test_end_to_end(self):
        with TemporaryDirectory() as td, patch.object(upgrade,"sources",tracks), \
                patch.object(assess,"sources",tracks):
            root = Path(td)
            pin = fixture(root)
            decisions = upgrade.prepare(root,pin)
            (root/"decisions.lock").write_bytes(decisions)
            blob = json.loads(assess.evaluate(root,pin,sha(decisions)))
            result = blob["results"]["title"]
            self.assertEqual(result["groups"],20)
            self.assertFalse(blob["all_gates"])
            for arm in result["arms"].values():
                self.assertEqual(arm["loss"]["adopt"],arm["loss"]["approved"])
                self.assertEqual(arm["loss"]["entry"],arm["loss"]["approved"])
                self.assertEqual(arm["admission"]["counts"]["exposures"],360)
                for family in ("learning","trend","safety"):
                    for record in arm[family].values():
                        self.assertEqual(len(record["group_totals"]),20)
                        self.assertEqual(len(set(record["line"])),1)
                        self.assertEqual(record["gain"],record["line"][0])

    def test_history_order_and_protected_margin(self):
        rng = Random(454)
        def matrix():
            return tuple(tuple(rng.randrange(35) for j in range(4)) for i in range(12))
        for i in range(40):
            a,b = matrix(),matrix()
            for mode in upgrade.CONTROLS:
                # decide runs the independent brute-force audit on every call.
                self.assertEqual(len(upgrade.decide(a,b,mode)),3)


if __name__ == "__main__":
    main()
