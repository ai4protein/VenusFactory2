from copy import deepcopy
import json
import unittest

import replay


class Historical(unittest.TestCase):
    def test_archive(self):
        report = replay.replay()
        self.assertEqual(report,json.loads((replay.ROOT/"exposure.json").read_bytes()))
        self.assertFalse(report["adequate"])
        data = report["pooled"]
        self.assertEqual((data["slots"],data["valid"],data["unique_targets"]),(176,172,35))
        for k,v in data["methods"].items():
            self.assertEqual(v["errors"]+v["corrected"]-v["introduced"],
                             data["methods"]["incumbent"]["errors"])
        for key,n in zip("RWA",(7,1,1)):
            self.assertEqual(report["by_error"][key]["eligible_paths"],n)

    def test_evidence_fixed_before_outcomes(self):
        original = replay.load()
        rows = replay.replay()["exposures"]
        for item in rows:
            p,g = item["path"],item["generation"]
            case = replay.event(original,p,g)
            self.assertNotIn(original[f"{p}-real"][g-1]["slot"],case["terminal"])
            changed = deepcopy(case)
            for key,x in changed["terminal"].items():
                changed["terminal"][key] = [-t for t in x]
            self.assertEqual(case["ballots"],changed["ballots"])
            self.assertEqual(replay.count(case)["valid_targets"],replay.count(changed)["valid_targets"])

    def test_refuse_wrong_parent(self):
        book = replay.load()
        row = replay.replay()["exposures"][0]
        p,g = row["path"],row["generation"]
        book[f"{p}-hidden"][g-1]["parent"] = None
        with self.assertRaisesRegex(ValueError,"unpaired"):
            replay.event(book,p,g)


if __name__=="__main__":
    unittest.main()
