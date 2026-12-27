"""Prospective indexing and hit accounting on synthetic development panels."""
from copy import deepcopy
import sys
from types import SimpleNamespace
from unittest import TestCase, mock

import numpy as np

import episodes as e
import learning as l
from tally import digest, wire


ARMS = ("linked", "concealed", "reassigned", "fresh")
# Load only the numerical functions. No scoring directory or delivery client.
with mock.patch.dict(sys.modules, writing=SimpleNamespace(ARMS=ARMS, LINES=range(6)),
                     metering=SimpleNamespace(), audit_tables=SimpleNamespace(),
                     evaluation=SimpleNamespace(), evidence=SimpleNamespace(),
                     recount=SimpleNamespace(), trajectory=SimpleNamespace()):
    import forward as f


def column(j):
    return dict(l.START, base=[100*int(i == j) for i in range(12)])


A, B, C, REJECTED = map(column, (1, 3, 4, 5))


def block(counts, width):
    hits = list(counts)+[0]*(12-len(counts))
    x = np.zeros((10, 12), dtype=np.int16)
    for j, count in enumerate(hits):
        x[count:count+5, j] = 1000
    query = e.Query(x, np.arange(10) >= 5, hits[2], tuple(hits))
    total = [width*h for h in hits]
    return [query]*width, dict(questions=width, available=5*width, hidden=5*width,
                               reachable=5*width, empty_hidden=0, uniform=2.5*width,
                               raw=total+[0]*3, ties=[0]*12+[width]*3, normalized=total)


def series(spec):
    fitted = dict(reference=2, slopes=[[0]*12]*3, fit=[block((0, 0, 5), 1)[1]])
    records, panels = [], []
    states = e.new_states(ARMS)
    for g, (proposals, counts, width) in enumerate(spec, 1):
        inputs = {arm: list(proposals) for arm in ARMS}
        samples = [block(row, width) for row in counts]
        panel = [q for q, _ in samples]
        states, rows, paths = e.step(states, inputs, g, panel=panel)
        records.append(dict(generation=g, panel=str(2010+2*g), fitted=deepcopy(fitted),
                            blocks=[b for _, b in samples], decisions=rows, paths=paths))
        panels.append(panel)
    return records, panels


def example():
    return series([
        ([A, None, l.START, A, REJECTED, A], [(2, 3, 1, 4, 2, 0)]*16, 1),
        ([B, B, B, None, B, B], [(4, 3, 2, 5, 4, 4)]*16, 2),
        ([C]*6, [(3, 5, 1, 3, 4, 2)]*32, 1),
    ])


def supplements(records, panels):
    return [f.build(records[:g], panel) for g, panel in enumerate(panels, 1)]


class HitCeilings(TestCase):
    def test_preliminary_is_not_for_sale(self):
        # Each lower episode pays six hits on the incumbent. Only the trial
        # changes, by the indicated number of hits in each upper quarter.
        for gains, change, best in (((3, 1, -2, -1), -2, 1), ((-1, 1, 2, 3), 0, 6),
                                    ((1, 1, 1, -2), 0, 2), ((3, -1, -1, -1), -3, 0)):
            counts = [(2, 2+(d if j == 1 else 0), 0) for d in gains for j in range(4)]
            records, _ = series([([A]*6, counts, 1)])
            with self.subTest(gains=gains):
                rows = f.ceilings(records)
                self.assertEqual(len(rows), 6)
                self.assertEqual(rows[0], dict(g=1, arm="shared", line=0, status="offered",
                                 slots=80, reference=0, incumbent=24, change=change,
                                 assigned=24+change, loss=best-change, bound=24+best,
                                 bound_minus_reference=24+best))

    def test_negative_ceiling_and_no_offer(self):
        # Both rules lose two trial hits before calibrating away future trials.
        counts = [(h, h, 2) for h in (3, 0, 2, 2)]*4
        records, _ = series([([A, None, l.START]*2, counts, 1)])
        rows = f.ceilings(records)
        self.assertEqual([r["status"] for r in rows], ["offered", "missing", "duplicate"]*2)
        for row in rows:
            self.assertEqual(row["incumbent"], 30)
            self.assertEqual((row["change"], row["assigned"], row["loss"]), (0, 30, 0))
            self.assertEqual((row["bound"], row["bound_minus_reference"]), (30, -2))

    def test_empty_panel_is_not_an_observation(self):
        records, panels = series([([A]*6, [], 1), ([B]*6, [(1, 1, 0, 2)]*16, 1)])
        self.assertEqual(f.ceilings(records[:1]), [])
        self.assertEqual([r["g"] for r in f.ceilings(records)], [2]*24)
        with self.assertRaises(ValueError):
            f.build(records[:1], panels[0])


class LaterPanels(TestCase):
    def setUp(self):
        self.records, self.panels = example()
        self.extra = supplements(self.records, self.panels)

    def test_prefix_binding_and_historical_programs_only(self):
        for g, item in enumerate(self.extra, 1):
            self.assertEqual(item["records"], [digest(wire(r)) for r in self.records[:g]])
            self.assertEqual(item["plan"], f.PLAN)
            self.assertTrue(set(item["extra"]).isdisjoint(self.records[g-1]["paths"]))
        self.assertEqual(self.extra[0]["extra"], {})
        self.assertEqual(set(self.extra[1]["extra"]), {l.fingerprint(REJECTED)})
        self.assertNotIn(l.fingerprint(C), self.extra[1]["extra"])
        self.assertEqual(set(self.extra[2]["extra"]), {l.fingerprint(REJECTED),
                                                        l.fingerprint(l.START)})
        full = f.history(self.records, self.extra)
        early = f.history(self.records[:2], self.extra[:2])
        for field in ("versions", "changes", "ceilings"):
            self.assertEqual(early[field], [r for r in full[field] if r["g"] <= 2])
        self.assertTrue(all(1 <= x["source"] <= x["g"] for x in full["versions"]))
        self.assertEqual(len(full["ceilings"]), 6+24+24)
        self.assertEqual(len(full["versions"]), 2*(6+24*2+24*3))
        self.assertEqual(len(full["changes"]), 4*(24+24))
        self.assertEqual({r["arm"] for r in full["versions"] if r["g"] == 1}, {"shared"})

    def test_missing_submission_uses_count_but_actual_policy_keeps_incumbent(self):
        result = f.history(self.records, self.extra)
        points = {(r["g"], r["source"], r["kind"]): r for r in result["versions"]
                  if r["arm"] == "linked" and r["line"] == 3}
        for kind, forced, reviewed in (("submitted", 128, 112), ("installed", 96, 88)):
            point = points[2, 2, kind]
            self.assertEqual((point["status"], point["slots"], point["reference"]),
                             ("missing", 160, 64))
            self.assertEqual((point["forced_hits"], point["reviewed_hits"]), (forced, reviewed))
        self.assertEqual(points[3, 2, "submitted"]["forced_hits"], 96)
        self.assertEqual(points[3, 2, "installed"]["forced_hits"], 160)
        ceiling = next(r for r in result["ceilings"] if (r["g"], r["arm"], r["line"])
                       == (2, "linked", 3))
        self.assertEqual((ceiling["assigned"], ceiling["bound"], ceiling["change"]), (88, 88, 0))
        # A rejected G1 submission still gets its own score on a later panel.
        old = {r["kind"]: r for r in result["versions"]
               if (r["g"], r["arm"], r["line"], r["source"]) == (3, "fresh", 4, 1)}
        self.assertEqual(old["submitted"]["reviewed_hits"], 56)
        self.assertEqual(old["installed"]["reviewed_hits"], 80)

    def test_commitments_bind_verifier_to_all_supplements_in_order(self):
        pins = tuple(digest(wire(s)) for s in self.extra)
        with mock.patch.object(f,"PINS",pins):
            self.assertEqual(f.confirmed(self.records,self.extra), f.history(self.records,self.extra))
            for bad in (self.extra[:-1], self.extra[::-1], None, self.extra+[{}]):
                with self.assertRaisesRegex(ValueError,"commitments"):
                    f.confirmed(self.records,bad)
            altered = deepcopy(self.extra)
            altered[1]["extra"] = {}
            with self.assertRaisesRegex(ValueError,"commitments"):
                f.confirmed(self.records,altered)
        self.assertEqual(len(set(f.PINS)),5)

    def test_stage_contributions_to_excess_hits(self):
        points = f.history(self.records, self.extra)["versions"]
        stages = ("preliminary", "trial", "monitor", "follow_up")
        for row in points:
            self.assertEqual(row["reviewed_preliminary"], 0)
            for mode in ("forced", "reviewed"):
                effects = [row[f"{mode}_{stage}"] for stage in stages]
                self.assertEqual(sum(effects), row[f"{mode}_hits"]-row["reference"])
                if (row["g"], row["source"], row["line"]) == (2, 2, 3):
                    delta = 16 if row["kind"] == "submitted" else 8
                    first = delta if mode == "forced" else 0
                    self.assertEqual(effects, [first, delta, delta, delta])
        unequal = [(2, v, 1) for v in (2, 3, 4, 5)]*4
        data, panels = series([([A]*6, unequal, 1)])
        point = f.history(data, supplements(data, panels))["versions"][0]
        self.assertEqual([point["forced_"+s] for s in stages], [4, 8, 12, 16])
        self.assertEqual([point["reviewed_"+s] for s in stages], [0, 8, 12, 16])

    def test_reject_consistent_but_false_single_column_hit(self):
        # All votes and costs remain valid. The fixed normalized column
        # uniquely determines this ranker's hit count on each block.
        altered = deepcopy(self.extra)
        episode = altered[1]["extra"][l.fingerprint(REJECTED)][0]
        episode["own"][0] -= 1
        episode["prefix"][0] -= 302400
        with self.assertRaises(ValueError):
            f.history(self.records, altered)

    def test_adjacent_decomposition_and_shared_anchor(self):
        out = f.history(self.records, self.extra)
        expected = {(2, "forced"): (-20, 40, 20, 40), (2, "reviewed"): (-15, 30, 15, 30),
                    (3, "forced"): (-20, 20, 0, -20), (3, "reviewed"): (-15, 15, 0, -15)}
        for row in out["changes"]:
            self.assertAlmostEqual(row["calendar"]+row["version"], row["total"])
            if row["line"] == 0:
                values = tuple(row[k] for k in ("calendar", "version", "total", "over_start"))
                self.assertEqual(values, expected[row["g"], row["mode"]])
                self.assertTrue(all(type(v) is float for v in values))

    def test_reject_misaligned_or_modified_evidence(self):
        for bad in (self.panels[1][:-1], self.panels[0]):
            with self.assertRaises(ValueError):
                f.build(self.records[:2], bad)
        with self.assertRaises(ValueError):
            f.history(self.records, self.extra[:-1])
        key = l.fingerprint(REJECTED)
        for mutation in ("plan", "digest", "injected", "lost", "weights", "decision", "current"):
            supplements = deepcopy(self.extra)
            data = deepcopy(self.records)
            item = supplements[1]
            if mutation == "plan":
                item["plan"] = "0"*64
            elif mutation == "digest":
                item["records"].reverse()
            elif mutation == "injected":
                item["extra"][l.fingerprint(C)] = item["extra"][key]
            elif mutation == "lost":
                del item["extra"][key]
            elif mutation == "weights":
                item["extra"][key][0]["weights"][1] += 1
            elif mutation == "decision":
                item["extra"][key][0]["costs"][0] += 1
            else:
                data[1]["decisions"]["linked"][0]["installed"] = l.fingerprint(A)
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                f.history(data, supplements)
