"""An alternative calculation of the design matrix and the four preceding flags."""
from copy import deepcopy
import random
import unittest

from test_records import corpus, synthetic
import records
import mention_split as a
import review_inputs as b


class Inputs(unittest.TestCase):
    def test_different_spellings(self):
        rng = random.Random(3901)
        for _ in range(180):
            words = ["".join(rng.choices("aabcβ09", k=rng.randint(1, 16))) for _ in range(6)]
            if rng.random() < 0.5:
                words[-1] = words[0]
            reference = [a.features(words[i], words[:i]) for i in range(1, 6)]
            self.assertEqual(reference, b.design(words))

    def test_on_both_sides_of_admission(self):
        items = corpus()
        query, _ = records.queries(items)
        for skip in ({}, {items[2].ticket: "old"}):
            payload = a.plan(items, query, skip)
            self.assertEqual(payload[0]["admitted"], not skip)
            self.assertEqual(b.review(items, skip, *payload), b.digest(b.encoded(payload[0])))

    def test_profile_menu_and_hidden_changes(self):
        items = [synthetic("713", "train", 1, False), synthetic("715", "test", 7)]
        query, _ = records.queries(items)
        signature = a.plan(items, query, {})
        k = items[-1].order
        ref = b.review(items, {}, *signature)
        self.assertEqual(len(ref), 64)
        for i in range(5):
            meta, fit, tasks, hidden = deepcopy(signature)
            if i == 0:
                meta["fit"] = meta["fit"][::-1]
            elif i == 1:
                tasks["med"][k]["x"][4][2] -= 1
            elif i == 2:
                tasks["med"][k]["split"] = "dev"
            elif i == 3:
                hidden["med"][k][5] = "4"*64
            else:
                tasks["med"][k]["y"].append(1)
            meta["fingerprints"]["policy"] = b.digest(b.encoded(tasks))
            meta["fingerprints"]["hidden"] = b.digest(b.encoded(hidden))
            with self.assertRaises(ValueError):
                b.review(items, {}, meta, fit, tasks, hidden)


if __name__ == "__main__":
    unittest.main()
