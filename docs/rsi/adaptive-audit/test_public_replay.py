from copy import deepcopy
import os
import unittest

import public_replay as r

a, h = r.a, r.hybrid


def claims():
    primary = dict(count=32, decisions=[str(i) for i in range(12)])
    stages = {a.SUPPORT: dict(count=32), a.ACTIONS: dict(confirm=primary),
              a.REPEAT: dict(confirm=primary, scalar=False), a.VERIFIED: dict(confirm=primary, scalar=True)}
    runs = [dict(block=i, decisions=str(i), details=str(12-i)) for i in range(12)]
    files = {p.relative_to(a.CODE).as_posix(): str(i) for i, p in enumerate(h.FILES)}
    return stages, dict(runs=deepcopy(runs), files=files), dict(runs=deepcopy(runs), scalar=True), deepcopy(primary), runs


class PublicReplay(unittest.TestCase):
    def test_all_actions(self):
        r.crosscheck(*claims())

    def test_mismatch(self):
        for code in range(5):
            sample = claims()
            if code == 0:
                sample[3]["decisions"][0] = "unknown"
            if code == 1:
                sample[4][-1]["details"] = "mismatch"
            if code == 2:
                sample[0][a.REPEAT]["scalar"] = True
            if code == 3:
                sample[1]["files"][h.FILES[3].relative_to(a.CODE).as_posix()] = "mismatch"
            if code == 4:
                sample[2]["runs"].reverse()
            with self.assertRaises(ValueError):
                r.crosscheck(*sample)

    def test_private_and_published_arrays_denied(self):
        guard = a.guard([a.VERIFIED, h.SECOND, a.TRAIN])
        guard("open", (a.TRAIN, "rb", os.O_RDONLY))
        for path in (*h.FILES, *r.t.TRACKS, a.FINAL, a.OPEN, r.flow.log.LOG,
                     a.ROOT/"questions_endpoint_00.json", a.SHARDS/"questions_support_00.json",
                     a.BASE.parent/"unrelated-cache"/"sample.keys.json"):
            with self.assertRaises(PermissionError):
                guard("open", (path, "rb", os.O_RDONLY))

    def test_arguments(self):
        for arguments in ([], ["--run"], ["--scalar", "0"*64, "wrong"]):
            with self.assertRaises(ValueError):
                r.run(arguments)


if __name__ == "__main__":
    unittest.main()
