"""Check all 153 histories on 600 invented manuscripts. This file has no service calls."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from source import require, encoded, sha, SUBJECTS
import alert_inputs
import alert_ledger
from study_runtime import editions as e
from test_alert_paths import example, invented


def synthetic(path, workers):
    cases = alert_inputs.subjects(*example())
    records = invented()
    require(len(cases) == 600 and len(records) == 153)
    first = alert_ledger.freeze(path, cases, records, create=True, workers=workers)
    again = alert_ledger.freeze(path, cases, records, create=False, workers=workers)
    require(encoded(first) == encoded(again))
    for field in SUBJECTS:
        totals = first["by_field"][field]
        require(totals["targets"] == 300 and totals["decisions"] == 300*153*36)
    return first


if __name__ == "__main__":
    require(len(sys.argv) == 2 and sys.argv[1] in tuple("123456"))
    sys.addaudithook(e.offline)
    with TemporaryDirectory() as temp:
        result = synthetic(Path(temp).resolve()/"invented.jsonl", int(sys.argv[1]))
    print("synthetic", sha(encoded(result)), result["bytes"], result["by_field"])
