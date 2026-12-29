"""Count two prespecified publication frames without retaining identifiers."""
from datetime import date
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parent / "program-review"
sys.path.insert(0, str(ARCHIVE))
import survey
from survey import digest, hashed, intake, need, pack, save

WINDOWS = ((date(1980, 1, 1), date(1997, 12, 31)),
           (date(2011, 1, 1), date(2017, 12, 31)))
LOG = HERE / "inventory.jsonl"


def counts():
    rows = list(map(json.loads, LOG.read_bytes().splitlines()))
    result = []
    for page, span in enumerate(WINDOWS, 1):
        key = hashed(survey.url(span))
        attempts = [row for row in rows if row["page"] == page]
        need(1 <= len(attempts) <= 4)
        for n, row in enumerate(attempts, 1):
            need(row["request"] == key and row["attempt"] == n and row["stage"] == "request")
            if n < len(attempts):
                need(row["state"] == "failed" and row["retry"])
        need(row["state"] == "ok" and row["http"] == 200)
        result.append(row["total"])
    need([r["page"] for r in rows] == sorted(r["page"] for r in rows)
         and {r["page"] for r in rows} == {1, 2})
    return result


def collect():
    need(not LOG.exists())
    opener = intake.build_opener(intake.Direct())
    previous = intake.url
    try:
        intake.url = survey.url
        for n, span in enumerate(WINDOWS, 1):
            try:
                intake.fetch(opener, span, n, log=lambda r: intake.audit(r, ledger=LOG),
                             parser=survey.size)
            except RuntimeError:
                print("Count failed", n, flush=True)
    finally:
        intake.url = previous


if __name__ == "__main__":
    need(sys.argv[1:] in (["--count"], ["--check"]))
    if sys.argv[1] == "--count":
        collect()
    print(counts())
