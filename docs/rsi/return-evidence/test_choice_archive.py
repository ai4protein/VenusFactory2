"""Exercise lossless transfer across process boundaries on mock article shapes."""
from copy import deepcopy
import unittest
import zlib

from archive_client import pack
import choice_archive as fixed
from test_assessment_inputs import actors, dummy


class Transfer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.actors = actors()
        cls.inputs, _ = dummy(3)

    def test_multiprocess(self):
        chunks = list(fixed.generate(self.actors, self.inputs, 2))
        self.assertEqual(len(chunks), 1)
        ordered = chunks[0]
        raw, binary = fixed.encode(ordered)
        copy = list(fixed.decode(binary))
        self.assertEqual(len(copy), 3)
        engine = fixed.trial.Replays(*self.actors)
        tally = fixed.status_tables.Inventory()
        for (idx, payload, caps), stored in zip(ordered, copy, strict=True):
            primary = engine.run(*self.inputs[idx])
            self.assertEqual(pack(primary), payload)
            self.assertEqual(pack(stored), payload)
            self.assertEqual(fixed.trial.extremes(primary), caps)
            for record in primary:
                tally.add(record)
        self.assertEqual(tally.summary()["cells"], 36)
        self.assertEqual(raw, b"".join(map(pack, copy)))
        for malformed in (binary[:-1], binary + zlib.compress(b"XX"),
                          zlib.compress(b"{}\n"), zlib.compress(b"[]\n" * 10)):
            with self.assertRaises(ValueError):
                list(fixed.decode(malformed))

    def test_legal_turns(self):
        table = fixed.status_tables.drafts(self.actors)
        self.assertEqual(len(table), 540)
        self.assertTrue(table[1]["missing"] and table[3]["missing"])
        self.assertTrue(all(q["submitted"] for q in table if q["missing"]))
        self.assertEqual(sum(q["submitted"] for q in table), 216)
        invalid = deepcopy(self.inputs)
        invalid[1000] = invalid.pop(783)
        with self.assertRaises(ValueError):
            list(fixed.generate(self.actors, invalid))
        with self.assertRaises(ValueError):
            list(fixed.generate(self.actors, self.inputs, 5))
        with self.assertRaises(ValueError):
            fixed.status_tables.count_vote({}, (0, 1, None), 2)


if __name__ == "__main__":
    unittest.main()
