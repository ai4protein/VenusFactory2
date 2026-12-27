"""Replay both frozen controls against the public development-only benchmark."""
from collections import Counter
import json
from math import lcm
from pathlib import Path
from unittest import TestCase

from precision import archival, reassign
from agent.scientist.evidence_lab import revision_rule as rr


def _offer(group, source, slot, row):
    # Each six-journal group is one disjoint subsequence of the archive order.
    return rr.Offer(f"{group}:{slot}", str(source), slot,
                    tuple(str(6*group+i) for i in range(6)),
                    tuple(map(int, row[:2])), tuple(map(int, row[2:4])))


def _reference(offer):
    a = sum(offer.a)
    return "R" if a <= 0 else ("A" if a + sum(offer.b) > 0 else "W")


def _feedback(group, block, names, matrix, seed):
    batches = [[] for _ in range(17)]
    for source, ids in zip(*block, strict=True):
        rows = matrix[group, ids]
        pairs = reassign(rows, [names[i] for i in ids], group+1, seed)
        for j, i in enumerate(ids):
            offer = _offer(group, source, names[i], rows[j])
            for batch, c in zip(batches, pairs[:, j], strict=True):
                batch.append(rr.Feedback(offer, _reference(offer), tuple(map(int, c))))
    return [tuple(batch) for batch in batches]


class UpdaterReplay(TestCase):
    def test_development_controls(self):
        data = json.loads(Path(__file__).with_name("precision_exact.json").read_bytes())
        self.assertTrue(data["historical_development_only"])
        seed, matrix, names, blocks, provenance = archival()
        self.assertEqual(provenance["values_sha256"], data["provenance"]["values_sha256"])
        self.assertFalse(any(provenance["joint_program_counts"].values()))
        for panel, first in (("one", 0), ("two", 29)):
            with self.subTest(panel=panel):
                self._compare(panel, first, data[panel]["point"], seed, matrix, names, blocks)

    def _compare(self, panel, first, expected, seed, matrix, names, blocks):
        # Weight each proposal equally within its source, then each source equally.
        sources, indexes = blocks[panel]
        common = lcm(*map(len, indexes))
        scale = common * len(sources) * 17 * 400_000
        offers, outcomes = [], {}
        regret = 0
        for group in range(first+12, first+29):
            for source, ids in zip(sources, indexes, strict=True):
                weight = common // len(ids)
                for i in ids:
                    row = matrix[group, i]
                    offer = _offer(group, source, names[i], row)
                    act = _reference(offer)
                    b, c = sum(offer.b), sum(map(int, row[4:]))
                    pay = {"R": 0, "W": b, "A": b+c}
                    regret += weight * (max(pay.values()) - pay[act])
                    offers.append(offer)
                    outcomes[offer.key] = weight, act, pay, c
        self.assertEqual(len(offers), len(outcomes))
        self.assertAlmostEqual(regret/scale, expected["reference"], delta=1e-11)
        programs = {"pooled": rr.POOLED, "conditional": rr.CONDITIONAL}
        gains, terminal = Counter(), Counter()
        for group in range(first, first+12):
            histories = _feedback(group, blocks["feedback"], names, matrix, seed)
            for field in ("key", "proposal", "source"):
                seen = {getattr(f.offer, field) for f in histories[0]}
                self.assertTrue(seen.isdisjoint(getattr(o, field) for o in offers))
            seen = {j for f in histories[0] for j in f.offer.journals}
            self.assertTrue(seen.isdisjoint(j for o in offers for j in o.journals))
            labels, judges = {}, {}
            for rule, program in programs.items():
                for i, batch in enumerate([*histories, None]):
                    name = f"{rule}_{i}"
                    labels[name] = rule, "Z" if batch is None else ("U" if i == 0 else "P")
                    judges[name] = rr.fit(program, batch)
            ballots = rr.ballots(tuple(offers), judges)
            self.assertEqual(len(ballots), len(outcomes))
            self.assertEqual({row.key for row in ballots}, outcomes.keys())
            for row in ballots:
                weight, act, pay, c = outcomes[row.key]
                self.assertEqual({k for k, _ in row.votes}, judges.keys())
                for key, vote in row.votes:
                    rule, arm = labels[key]
                    gains[rule, arm] += weight * (pay[vote] - pay[act])
                    if arm == "Z":
                        self.assertEqual(vote, act)
                    if arm == "U" and c and (vote == "A") != (act == "A"):
                        bad = (act == "A") == (c < 0)
                        kind = "corrected" if bad else "introduced"
                        terminal[rule, kind, act] += weight * abs(c)
        scale *= 12
        for rule in programs:
            values = {m: gains[rule, m]/(scale*(16 if m == "P" else 1)) for m in "UPZ"}
            values["D"] = values["U"] - values["P"]
            for metric, value in values.items():
                self.assertAlmostEqual(value, expected[rule][metric], delta=1e-11,
                                       msg=f"{panel} {rule} {metric}")
            for kind in ("corrected", "introduced"):
                for act in "RWA":
                    self.assertAlmostEqual(terminal[rule, kind, act]/scale, expected[rule][kind][act],
                                           delta=1e-11, msg=f"{panel} {rule} {kind} {act}")
