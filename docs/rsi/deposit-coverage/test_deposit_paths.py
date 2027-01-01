"""No raw records or written programs are used in these checks."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

import deposit_paths as paths
from test_access_archive import fixture


class Private(unittest.TestCase):
    def test_guard(self):
        place = Path(__file__).resolve().parent
        dest = place/"no-output"
        hook = paths.restricted(dest)
        hook("open", (dest, "xb", 0))
        for event in ("socket.connect", "socket.getaddrinfo", "os.exec", "subprocess.Popen"):
            self.assertRaises(PermissionError, hook, event, ())
        for path in (11, dest.with_name("no-output-2"), place/"outcomes.json", place/"fit.json",
                     place.parent/"evidence-availability"/"outcomes.json", b"outcomes.json"):
            self.assertRaises(PermissionError, hook, "open", (path, "r", 0))

    def test_numerical_path(self):
        fit, sample, records = fixture()
        groups = sample["tasks"]["supplements"][:1]
        a, = paths.compute(groups, fit, records)
        b, = paths.compute(groups, fit, records, independent=True)
        seal = paths.receipt(a, 0)
        self.assertEqual(seal, paths.receipt(b, 0))
        info = paths.checked([seal], 1)
        self.assertEqual(info["records"], 180)
        for fault in ("numerical", "index", "bytes", "rows"):
            item = deepcopy(seal)
            item[fault] = "missing" if fault == "numerical" else -1
            self.assertRaises(ValueError, paths.checked, [item], 1)
        with self.assertRaises(ValueError):
            list(paths.confirmed(groups, fit, records, [dict(seal, numerical="0"*64)]))

    def test_no_hidden_target(self):
        fit, sample, rows = fixture()
        groups = sample["tasks"]["text"][:1]
        groups[0]["later"] = [1, 1, 0, 0]
        for independent in (False, True):
            with self.assertRaises(ValueError):
                next(paths.compute(groups, fit, rows, independent=independent))
        with self.assertRaises(ValueError):
            next(paths.compute(sample["tasks"]["supplements"], fit, rows[:-1], independent=True))


def simulate(mode, width):
    """Deliberately irreversible read guard for a separate process. Nothing is written."""
    from deposit_service import HERE
    fit, data, records = fixture()
    examples = data["tasks"]["text"]
    groups = [examples[i % 2] for i in range(width)]
    sys.addaudithook(paths.restricted(HERE/"unused.simulation"))
    stream = paths.compute(groups, fit, records, independent=mode == "replay", echo=True)
    seals = [paths.receipt(facts, i) for i, facts in enumerate(stream)]
    print("synthetic path", paths.checked(seals, len(groups)))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] in ("decide", "replay") and sys.argv[2] in ("1", "143"):
        simulate(sys.argv[1], int(sys.argv[2]))
    else:
        unittest.main()
