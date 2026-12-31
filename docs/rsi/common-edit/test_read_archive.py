"""Check that reduced requests conserve the original 8,000 slots without replacement."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import read_archive as a
from test_fetch_archive import source


class Attempts(unittest.TestCase):
    def test_sequence(self):
        records = [(2019, str(k + 1)) for k in range(8000)]
        jobs = list(a.base.requests(records))
        groups = list(a.halves(jobs))
        self.assertEqual(len({k for k, _, _ in groups}), 154)
        self.assertEqual([v for _, packet, _ in groups for v in packet], [x for _, x in records[300:]])
        self.assertTrue(all(len(packet) == 50 for _, packet, _ in groups))
        with self.assertRaises(ValueError):
            list(a.halves(jobs[1:]))

    def example(self):
        jobs = list(a.base.requests([(2019, str(k + 1)) for k in range(8000)]))
        return next(a.halves(jobs))

    @patch("read_archive.time.sleep")
    @patch("read_archive.network")
    def test_failures(self, net, delay):
        item = self.example()
        for status in ("denied", "temporary"):
            net.reset_mock()
            net.return_value = (status, 500, b"quota exceeded")
            with TemporaryDirectory() as folder:
                for _ in range(2):
                    with self.assertRaises(ValueError):
                        a.subsequent(Path(folder).resolve(), *item, True)
                self.assertEqual(net.call_count, 1)
        net.reset_mock()
        net.return_value = ("temporary", 500, b"please try again")
        delay.reset_mock()
        with TemporaryDirectory() as folder:
            for _ in range(2):
                with self.assertRaises(ValueError):
                    a.subsequent(Path(folder).resolve(), *item, True)
            self.assertEqual(net.call_count, 3)
        self.assertEqual([q.args[0] for q in delay.call_args_list], [10.25, 60.25, 120.25])

    @patch("read_archive.time.sleep")
    @patch("read_archive.network")
    def test_recover(self, net, delay):
        item = self.example()
        net.side_effect = [("temporary", 500, b"internal"), ("ok", 200, source(item[1]))]
        with TemporaryDirectory() as folder:
            path = Path(folder).resolve()
            rows, log = a.subsequent(path, *item, True)
            self.assertEqual(list(rows), item[1])
            self.assertEqual(len(log), 2)
            self.assertEqual(log, a.subsequent(path, *item, False)[1])
            self.assertEqual(net.call_count, 2)
            f = next(path.glob("*.bin"))
            f.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                a.subsequent(path, *item, True)
            self.assertEqual(net.call_count, 2)


if __name__ == "__main__":
    unittest.main()
