from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import unlock
from unlock import digest, freeze, inputs, pack, sensitivity


class Release(TestCase):
    def test_changed_decisions(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"intent.json"
            freeze(path, [1], True)
            freeze(path, [1], False)
            for write in (False, True):
                with self.assertRaises(ValueError):
                    freeze(path, [0], write)

    def test_order_and_flags(self):
        def sample():
            journal = [[[400000]*20, [0]*20] for _ in range(2)]
            return dict(rows=[journal, journal], order=[list(range(9)) for _ in range(2)],
                        seen=[False, True], strict=[True, True])

        def verify(batch):
            with TemporaryDirectory() as tmp:
                panel, summary = Path(tmp)/"inputs.json", Path(tmp)/"flow.json"
                panel.write_bytes(pack([batch, batch]))
                facts = dict(seen=1, tied=0, test=2, signature=digest(pack(batch)),
                             detectable=sensitivity(2))
                summary.write_bytes(pack(dict(periods=[facts, facts], seal=digest(panel.read_bytes()))))
                with patch.object(unlock, "FLOW", summary):
                    return inputs(panel)

        self.assertEqual(verify(sample()), [sample(), sample()])
        corrupt = sample()
        corrupt["order"][0][0] = 8
        with self.assertRaises(ValueError):
            verify(corrupt)
        corrupt = sample()
        corrupt["rows"][0][1][1][17] = False
        with self.assertRaises(ValueError):
            verify(corrupt)
