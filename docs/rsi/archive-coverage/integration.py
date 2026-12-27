"""Exercise the complete numerical replay on simulated journal counts only."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import unittest

import study
from access import pack, sha
import acquire
import campaign
import pilot
import sample
from test_protocol import schedule, block


def fixture(data,dest):
    series,blocks,ledger,events,_,attempts = schedule(True)
    blocks.append(block(sample.TEST,80))
    train = block(1999,180)
    groups = train["groups"]
    rows = train["rows"]
    early = dict(rows=rows,groups=groups,lock=pilot.pin(),results=pilot.support(rows,groups))
    early_pin = campaign.write(data/"pilot.json",early)
    checks = acquire.panels(blocks)
    flow = dict(protocol=sample.pin(),panels=checks,pilot=early_pin,sample_gate=True,
                capacity=sample.capacity(blocks,checks))
    assert flow["capacity"]["advance"] and early["results"]["advance"]
    coverage = campaign.write(data/"flow.json",flow)
    opened = [campaign.write(data/f"release{i}.json",v) for i,v in enumerate(blocks[:6])]
    last = campaign.write(data/"held.json",blocks[-1])
    seal = campaign.write(data/"split.lock",dict(protocol=sample.pin(),flow=coverage,
                           development=opened,held=last))
    def records(name,items):
        raw = b"".join(map(pack,items))
        (dest/name).write_bytes(raw)
        return sha(raw)
    spec = dict(methods=study.methods(),split=seal,
                policies=campaign.write(dest/"policies.json",campaign.projection(series)),
                requests=records("requests.jsonl",ledger),attempts=records("attempts.jsonl",attempts),
                releases=records("releases.jsonl",events))
    return campaign.write(dest/"programs.lock",spec)


class Pipeline(TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.data = Path(work.name)/"data"
        self.dest = Path(work.name)/"delivery"
        self.data.mkdir()
        self.dest.mkdir()
        self.signature = fixture(self.data,self.dest)

    def test_changed_ledger_stops_before_evaluation(self):
        path = self.dest/"requests.jsonl"
        path.write_bytes(path.read_bytes()+b" ")
        opened = []
        original = campaign.sealed
        def inspect(p,k):
            opened.append(p.name)
            return original(p,k)
        with patch("campaign.sealed",side_effect=inspect),self.assertRaises(ValueError):
            study.assess(self.data,self.dest,self.signature,publish=True)
        self.assertNotIn("held.json",opened)
        self.assertFalse((self.dest/"results.json").exists())

    def test_numerical_round_trip(self):
        with redirect_stdout(StringIO()) as log:
            study.assess(self.data,self.dest,self.signature,publish=True)
        for key in ("results","corrections","attribution"):
            self.assertTrue((self.dest/(key+".json")).is_file())
        self.assertIn("Independent decisions and intervals agree",log.getvalue())


if __name__=="__main__":
    unittest.main()
