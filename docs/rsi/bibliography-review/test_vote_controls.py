from itertools import product
from unittest import TestCase

from agent.scientist.evidence_lab.vote_credit import Episode, Memory, replay
from vote_controls import controls, summarize


def panel(number=1):
    m = Memory(10)
    for n, votes in enumerate(product((False, True), repeat=3), 1):
        e = Episode(n, 10, ((-1)**n, n-4, 3-n, 5-n), votes)
        key = dict(g=number, arm="shared", line=0, episode=n, stage_slots=10)
        yield e, {r["method"]: r for r in controls(key, m, e, replay(m, e))}
        m = m.complete(e)


class TestControls(TestCase):
    def test_fixed_preferences_and_ceiling(self):
        for e, methods in panel():
            self.assertEqual(len(methods),18)
            for k in range(4):
                value = methods[f"prefer_{k}"]
                desired = tuple(j<k for j in range(3))
                mask = list(e.votes)
                for j in range(3):
                    if desired[j] != mask[j]:
                        mask[j] = desired[j]
                        break
                h = (mask+[False]).index(False)
                self.assertEqual((value["used"],value["gain"]),
                                 (h,sum(e.differences[1:h+1])-e.realized))
            for j in range(3):
                for b in (0,1):
                    expected = list(e.votes)
                    expected[j] = bool(b)
                    self.assertEqual(methods[f"force_{j+1}_{b}"]["used"],
                                     (expected+[False]).index(False))
            self.assertTrue(all(r["gain"] <= methods["ceiling"]["gain"] for r in methods.values()))

    def test_permutation_of_only_previous_hindsight_values(self):
        a = Episode(1,10,(1,-4,1,0),(False, False, False))
        b = Episode(2,10,(-1,-1,1,2),(False, False, False))
        book = Memory(10,(a,b))
        self.assertEqual(book.advise("rotated_hindsight",(2,),False).value,2)
        self.assertEqual(book.advise("hindsight",(2,),False).value,-3)
        self.assertEqual(book.advise("rotated",(2,),False).value,-1)

    def test_paired_comparisons(self):
        raw = [r for _,m in panel() for r in m.values()]
        plus = [r | dict(line=1) for r in raw]
        merged = list(summarize(raw + plus))
        self.assertEqual(len(merged), 36)
        pooled = {r["method"]:r for r in merged if r["arm"] == "pooled"}
        for k, entry in pooled.items():
            self.assertEqual(entry["slots"], 640)
            self.assertEqual(entry["w_minus_control"],pooled["continuation"]["gain"]-entry["gain"])
            self.assertAlmostEqual(entry["v_low"],entry["v_minus_control"]*100/640)
        for broken in (raw[:-1], raw+raw):
            with self.assertRaises(ValueError):
                list(summarize(broken))
