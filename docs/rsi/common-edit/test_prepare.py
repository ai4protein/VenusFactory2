"""Exercise staged permissions with synthetic articles and per-stage private inputs."""
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import prepare_training as pt
from test_projection import frame
from test_case_replay import extract, lesson


class Stages(unittest.TestCase):
    def test_guard(self):
        for mode in ("--feedback", "--outcomes", "--support", "--predict"):
            with self.assertRaises(ValueError):
                pt.run([mode, "a"])

    def test_labels(self):
        data, stream = frame()
        with TemporaryDirectory() as d:
            root = Path(d).resolve()
            raw = pt.pack({"sample": "example"})
            pos = pt.pack({"lock": pt.sha(raw)})
            lock = pt.pack({"positions": pt.sha(pos)})
            for name, value in [("before", raw), ("vectors", pos), ("example", lock)]:
                (root / name).write_bytes(value)
            with (patch.object(pt.projection, "LOCK", root / "before"),
                  patch.object(pt.projection, "STATUS", root / "vectors"),
                  patch.object(pt, "LOCK", root / "example"),
                  patch.object(pt, "spec", return_value=lock),
                  patch.object(pt.projection, "allocation", return_value=(data, "archive")),
                  patch.object(pt.projection.sample, "verified_articles", return_value=stream),
                  patch.object(pt.read_positions, "stage") as replay):
                replay.return_value = pt.read_positions.readback(data["roster"], stream, "teaching")
                payload, status = pt.apply(pt.sha(lock))
                self.assertEqual(pt.pack(replay.return_value), payload)
                replay.assert_called_once_with(pt.sha(pos), "teaching")
                self.assertIn(pt.sha(payload).encode(), status)
                replay.return_value["0"]["support"][2] ^= 1
                with self.assertRaises(ValueError):
                    pt.apply(pt.sha(lock))
                with self.assertRaises(ValueError):
                    pt.apply("0" * 64)

    def test_assessment(self):
        inputs = extract(lesson(664))
        with (patch.object(pt, "document", return_value={"plan": "only_teaching"}),
              patch.object(pt, "matrices", return_value=inputs) as source):
            data = pt.assess("examples")
            source.assert_called_once_with("only_teaching")
            self.assertEqual(data["eligible"], not data["unmet"])
            self.assertIn("opportunities", data["teaching"])
            self.assertEqual(len(data["teaching"]["fingerprints"]), 12)
            self.assertEqual(set(data), {"seal", "controls", "teaching", "eligible", "unmet"})


if __name__ == "__main__":
    unittest.main()
