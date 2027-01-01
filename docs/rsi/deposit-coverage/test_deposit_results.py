"""Rehearse transfer with artificial data. No model calls or real outcomes."""
from copy import deepcopy
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import deposit_results as study
from deposit_service import pack
from test_deposit_statistics import synthetic


def fake(n=6):
    study.need(n in (6, 143))
    members = [0, 1, 1, 2, 2, 1]
    primary = dict(learning=True, decisions=False, procedure=True)
    if n == 143:
        members = [*range(29), *([0]*40), *[1+i % 28 for i in range(74)]]
    assignments = dict(members=members, contact=[i % 3 == 1 for i in range(n)])
    return dict(cells=synthetic(n)), assignments, primary


class Summary(unittest.TestCase):
    def test_synthetic_publication(self):
        files, source, earlier = fake()
        peer = study.review
        evidence = study.evaluate(files["cells"], source, earlier, repetitions=300)
        summary, means, estimates = evidence
        copy = json.loads(pack(summary))
        self.assertEqual(summary, copy)
        self.assertFalse(any(copy["criteria"]["external"].values()))
        for recalc in (False, True):
            rechecked = peer.cross_check(copy, source, files["cells"], means, estimates, earlier, recalc, 300)
            self.assertEqual(rechecked, copy["criteria"]["external"])
        bad = deepcopy(copy)
        bad["criteria"]["external"]["learning"] = True
        self.assertRaises(ValueError, peer.cross_check, bad, source, files["cells"], means,
                          estimates, earlier, False, 300)

    def test_file_hashes(self):
        files, source, earlier = fake()
        peer = study.review
        data = study.evaluate(files["cells"], source, earlier, 300)
        with TemporaryDirectory() as name, ExitStack() as context:
            folder = Path(name).resolve()
            location = folder/peer.LOCK.name
            context.enter_context(patch.object(study, "HERE", folder))
            context.enter_context(patch.object(peer, "HERE", folder))
            context.enter_context(patch.object(peer, "LOCK", location))
            context.enter_context(patch.object(study, "evaluate", return_value=data))
            context.enter_context(patch.object(peer.phases, "bundle", return_value=(files, source)))
            context.enter_context(patch.object(peer, "original", return_value=earlier))
            first, second = "5"*64, "b"*64
            study.run(["--record", first, second])
            self.assertRaises(ValueError, study.run, ["--record", first, second])
            study.run(["--check", first, second])
            digest = sha256(location.read_bytes()).hexdigest()
            # The production reader never accepts a smaller number of resamples.
            with self.assertRaises(ValueError):
                peer.audit(digest)
            replay = peer.cross_check

            def capped(*args):
                return replay(*args, count=300)
            context.enter_context(patch.object(peer, "cross_check", side_effect=capped))
            result = peer.audit(digest, False, True)
            self.assertEqual(result[:2], (first, second))
            (folder/"means.csv").write_bytes(b"changed")
            self.assertRaises(ValueError, peer.audit, digest)

    def test_original_binding(self):
        with patch.object(study.review.earlier, "inspect", return_value=("key", {})), \
                patch.object(study.review.phases.verify, "evidence", return_value=(None,)*5+({"original": 5},)), \
                patch.object(study.review, "document", side_effect=[{"original": "source"}, {"original": 7}]):
            self.assertRaises(ValueError, study.review.original, "wrong")


def practice():
    files, source, primary = fake(143)
    summary, means, estimates = study.evaluate(files["cells"], source, primary)
    study.review.cross_check(summary, source, files["cells"], means, estimates, primary, True)
    need = study.need
    need(len(source["members"]) == 143 and len(set(source["members"])) == 29)
    need(len(files["cells"].splitlines()) == 25_741)
    need(len(estimates.splitlines()) == 38)
    need(len(means.splitlines()) == 16)
    print("artificial", 25_740, 37, 50_000, sha256(pack(summary)+means+estimates).hexdigest(), flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--exercise"]:
        practice()
    else:
        unittest.main()
