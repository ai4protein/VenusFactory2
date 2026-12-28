"""Pinned dependency and separate entry points for offline and network checks."""
from pathlib import Path
import sys
import unittest

from supplement import HERE, XL, digest, log, need, retrieve, save


def check(wheel, mode):
    need(digest(wheel.read_bytes()) == XL and mode in ("test", "layout"))
    sys.path.insert(0, str(wheel.resolve()))
    import xlrd
    need(xlrd.__file__.startswith(str(wheel.resolve())) and xlrd.__version__=="2.0.2")
    from verify_rows import check_layout
    if mode == "test":
        suite = unittest.defaultTestLoader.discover(str(HERE))
        need(suite.countTestCases() >= 18)
        need(unittest.TextTestRunner().run(suite).wasSuccessful())
    else:
        from roster import PIN
        events = HERE/"structure.jsonl"
        raw = retrieve(events, PIN)
        try:
            result = check_layout(raw)
            print(result)
            need(result["sheets"] == 1 and result["header_rows"] == 1 and
                 result["data_rows"] == 65535 and not result["gaps"])
            print(save(HERE/"structure.json", result))
        except Exception as exc:
            log(events, dict(stage="structure", state="failed", kind=type(exc).__name__))
            raise


if __name__ == "__main__":
    need(len(sys.argv) == 3)
    check(Path(sys.argv[1]), sys.argv[2])
