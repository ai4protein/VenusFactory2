"""Check the disjoint source names with different records in each catalogue."""
from types import SimpleNamespace as Bag
from unittest import TestCase

from intake import inventory
import versions as v

KEYS = ("identities", "expanded", "additional", "web", "common_edit")
NAMES = dict(zip(("identities", "expanded", "additional_intake", "web", "common_edit"), KEYS, strict=True))


def exercise(names=NAMES, missing=False):
    def old():
        d = {k: ["recent", "shared"] if k == "additional" else [] for k in KEYS}
        return dict(d, venues=[], people=[])

    def history(query, stage, reader):
        if not query[-1]["numbers"] or any(q["numbers"] for q in query[:-1]):
            raise ValueError("Unexpected identifiers")
        return {} if missing else {"additional": {"older", "shared"}}, {"tested": len(query)}

    reader = Bag(history=Bag(previous=Bag(prior=Bag(historical=Bag(history=history)))),
                 old=old, screen=Bag(SOURCE=names, HISTORY=("additional",)))
    data = [{"keys": [x], "day": "2020-03-01", "key": x, "correspondent": x, "problems": []}
            for x in ("older", "recent", "shared", "other", "previous")]
    hits, counts = inventory(data, reader, None, None, [dict(keys=["previous"], numbers=[1])])
    return v.eligible(data, hits), counts


class History(TestCase):
    def test_two_disjoint_hits_and_joint_hit(self):
        (kept, flow), counts = exercise()
        self.assertEqual([x["key"] for x in kept], ["other"])
        self.assertEqual(flow["sources"]["additional"], 2)
        self.assertEqual(flow["sources"]["additional_intake"], 2)
        self.assertEqual(flow["sources"]["previous_intake"], 1)
        self.assertEqual(flow["first"]["history"], 4)
        self.assertEqual(counts["tested"], 6)

    def test_original_collision_still_rejected(self):
        with self.assertRaisesRegex(ValueError, "Duplicate source"):
            exercise(dict(zip(KEYS, KEYS, strict=True)))

    def test_lost_source_fails(self):
        with self.assertRaisesRegex(ValueError, "Previous aliases"):
            exercise(dict(NAMES, common_edit="web"))
        with self.assertRaisesRegex(ValueError, "Historical completeness"):
            exercise(missing=True)
