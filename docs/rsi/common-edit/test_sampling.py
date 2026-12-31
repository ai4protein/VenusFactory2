"""Numerical capacity checks over a complete artificial sample of the planned size."""
import unittest

from test_article_frame import articles
import sample_articles as s


def synthetic():
    frames = articles([14] * 400 + [8] * 300)
    for j, row in enumerate(frames):
        row["year"] = 2016 + j % 10
    known = dict(identities=[], expanded=[], additional=[], web=[], venues=["id0", "id1"], people=[])
    data = {k: set() for k in s.prior.screen_index.ORDER[1:]}
    return frames, known, data


class Allocation(unittest.TestCase):
    def test_history(self):
        frames, known, data = synthetic()
        for index, field in enumerate(data):
            data[field].add(frames[index]["keys"][0])
        for rank, name in enumerate(("web", "identities", "expanded", "additional"), 10):
            known[name].append(frames[rank]["keys"][0])
        private, result = s.assemble(frames, known, data)
        flow = result["flow"]["total"]
        self.assertEqual(flow["first"]["eligible"], 8000 - len(data) - 4)
        self.assertTrue(all(flow["first"][key] == 1 for key in data))
        self.assertEqual(flow["first"]["additional_intake"], 1)
        self.assertEqual(flow["first"]["additional"], 1)
        self.assertEqual(len(private["records"]), 8000)
        self.assertTrue(result["sample"]["capacity"])
        self.assertGreater(result["sample"]["pairing"]["capped"], 0)
        first = [p for p in private["roster"]]
        for row in frames:
            row["people"] = ["new"] + row["people"]
        other, summary = s.assemble(frames, known, data)
        self.assertFalse(summary["sample"]["capacity"])
        self.assertEqual([p["order"] for p in first], [p["order"] for p in other["roster"]])

    def test_exhausted(self):
        frames, known, data = synthetic()
        known["additional"] = [x["keys"][0] for x in frames]
        output, result = s.assemble(frames, known, data)
        self.assertEqual(output["roster"], [])
        self.assertFalse(result["sample"]["capacity"])
        with self.assertRaises(ValueError):
            s.assemble(frames[:-1], known, data)
        frames[-1]["year"] = 2017
        with self.assertRaises(ValueError):
            s.assemble(frames, known, data)


if __name__ == "__main__":
    unittest.main()
