"""Compare the standalone reader with independent fabricated panels and actions."""

import json
import sys
import unittest
from pathlib import Path

import external_recount as r

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "journal-evaluation"))
import eval_fixture as fixture  # noqa: E402
import eval_rehearsal as fabricated  # noqa: E402
import eval_scores as study  # noqa: E402


class Example(unittest.TestCase):
    def test_artificial_book(self):
        data = fixture.make_evidence(4)
        _, writers = fabricated.draw(4)
        actions = fabricated.encode_actions(data, writers)
        read = fabricated.reader(actions)
        menus = read("menus.jsonl")
        self.assertEqual([v["unit"] for v in menus], list(fixture.UNITS))
        for constant in (False, True):
            truth = fixture.fake_scores(constant=constant)
            record = r.Audit()
            for block in r.BLOCKS:
                votes = read(f"choices_{block}.jsonl")
                ratings = read(f"ratings_{block}.jsonl")
                for j, m, v, rat in zip(fixture.UNITS, menus, votes, ratings, strict=True):
                    book = study.prices(m, truth[j])
                    numbers, values = study.component(book, v["arms"], rat["arms"], 4)
                    utility = {"unit": j, "block": block, "arms": json.loads(json.dumps(numbers))}
                    item = {"unit": j, "block": block, "differences": values}
                    record.add(block, j, m, truth[j]["mrr"], v, utility, item)
                    self.assertEqual(len(record.points[block, j]), 53)
                    if constant:
                        self.assertTrue(all(n == 0 for n in record.points[block, j].values()))
            self.assertEqual(len(record.points), 24)
            for a in r.ARMS:
                for step in range(1, 5):
                    counters = record.events[a, step]
                    self.assertEqual(counters["slots"], 24)
                    self.assertEqual(
                        counters["gain"], record.profiles[a, step]["P"] - record.profiles[a, step - 1]["P"]
                    )
                    if constant:
                        self.assertEqual(counters["any_errors"], 0)


if __name__ == "__main__":
    unittest.main()
