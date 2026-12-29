from unittest import TestCase

from schedule import roles


def mock(i, n=20):
    return {f"{i}/{k}": list(range(n)) for k in range(120)}


class Schedule(TestCase):
    def test_journals_have_one_role(self):
        common = mock("shared")
        a = common | mock("early") | mock("fit", 19) | mock("late", 8)
        b = common | mock("late") | mock("fit", 1)
        seen = {j for j in a if int(j.split("/")[1]) % 3 == 0}
        schedule = roles([a, b], seen)
        flattened = [j for slot in schedule for pop in slot.values() for j in pop]
        self.assertCountEqual(flattened, sorted(a.keys() | b.keys()))
        for slot, original in zip(schedule, [a, b], strict=True):
            self.assertEqual(len(slot["test"]) + len(slot["reserve"]), 120 if original is a else 240)
            self.assertTrue(all(j.startswith("fit/") for j in slot["fit"]))
            for j in slot["test"] + slot["reserve"]:
                self.assertGreaterEqual(len(original[j]), 20)
        self.assertEqual(roles([dict(reversed(list(x.items()))) for x in [a, b]], seen), schedule)

    def test_no_payload_dependence(self):
        frames = [mock(0) | mock(3, 10), mock(1) | mock(4, 10)]
        shaped = [{j: [None] * len(v) for j, v in x.items()} for x in frames]
        self.assertEqual(roles(shaped, set()), roles(frames, set()))

    def test_small_cells_and_overlapping_frames(self):
        both = mock("common")
        a = {"s": [1], "u": [1]*20} | both
        b = {"t": [1], "u": [1]*19, "v": [1]*21} | both
        left, right = roles([a, b], set(both))
        self.assertEqual(left, dict(test=["u"], fit=["s"], reserve=[]))
        self.assertEqual(right["test"][0], "v")
        self.assertEqual(len(right["reserve"]), 60)
        self.assertEqual(right["fit"], ["t"])
        self.assertEqual(set(right["test"][1:] + right["reserve"]), set(both))

    def test_known_cut_and_stratum_rounding(self):
        # Explicit expectations, independent of insertion order.
        from hashlib import sha256
        keys = [str(i) for i in range(11)]
        g = {j: [None]*20 for j in keys}
        slots = roles([g, {}], set(keys[5:]))
        expected = []
        for row in (keys[:5], keys[5:]):
            ranked = sorted(row, key=lambda j: sha256(("transfer-role/" + j).encode()).digest())
            expected.extend([ranked[k] for k in range(len(row)) if k % 2 == 0])
        self.assertEqual(slots[0]["test"], expected)
        self.assertEqual(len(slots[0]["reserve"]), 5)
