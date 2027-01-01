"""Read only public Europe PMC citation metadata. Raw replies never enter the study repository."""
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlencode

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "return-evidence"
CLIENT = "eae49e3e5a69d678f7909489ba1cd031a679b79fd8ec0300fde8e6d1e2f43844"
sys.path.insert(0, str(PREVIOUS))
try:
    import archive_client as http
    from archive_client import need, pack, put, read, sha, document
finally:
    sys.path.pop(0)

need(http.HERE == PREVIOUS and sha(read(PREVIOUS / "archive_client.py")) == CLIENT)
YEARS = (2023, 2024, 2025)
FIELDS = ("id", "pmid", "doi", "title", "authorString", "journalTitle", "journalIssn",
          "pubType", "firstPublicationDate", "hasSuppl", "inEPMC")
SOURCE = 'SRC:MED AND PUB_TYPE:"Journal Article" AND (TITLE:protein OR TITLE:proteins) AND FIRST_PDATE:'
SPEC = HERE / "capacity.lock"
OUTPUT = HERE / "capacity.json"


def home():
    value = Path(os.environ["VF2_ACCESS_CACHE"])
    need(value.is_absolute() and value.resolve() == value and value.is_dir()
         and not value.is_relative_to(HERE.parents[2]))
    return value


def order(topic, *items):
    return sha(pack(["evidence-availability", topic, *items]))


def span(year):
    need(year in YEARS)
    return SOURCE + f"[{year}-01-01 TO {year}-12-31]"


def address(query, size, cursor="*"):
    need(query.startswith(SOURCE) and query.isascii() and query.isprintable())
    need(type(size) is int and 1 <= size <= 1000)
    need(type(cursor) is str and cursor and cursor.isprintable() and cursor.isascii())
    query_args = dict(query=query, resultType="lite", pageSize=size, format="json", cursorMark=cursor)
    url = http.SITE + urlencode(sorted(query_args.items()))
    need(len(url) < 3600)
    return url


def _unique(items):
    obj = dict(items)
    need(len(obj) == len(items), "Multiple values for a JSON key")
    return obj


def validate(payload, term, size):
    record = json.loads(payload, object_pairs_hook=_unique)
    need(type(record) is dict and not {"error", "errMsg", "errors", "errorMessage"}.intersection(record))
    n = record.get("hitCount")
    need(type(n) is int and 0 <= n <= 500_000)
    query = record["request"]
    need(query.get("queryString") == term and query.get("resultType", "").lower() == "lite")
    need(query.get("pageSize") == size)
    rows = record["resultList"].get("result", [])
    need(type(rows) is list and len(rows) <= size)
    for row in rows:
        need(row.get("source") == "MED" and bool(re.fullmatch("[1-9][0-9]{0,10}", row["id"])))
        need(not {"abstractText", "fullText", "authorList"}.intersection(row))
    return n, rows, record.get("nextCursorMark")


def config():
    return pack(dict(source=http.SITE, client=CLIENT, years=YEARS,
                     requests=[sha(address(span(y), 1).encode()) for y in YEARS],
                     files={p: sha(read(HERE / p)) for p in ("QUESTION.md", "availability.py",
                                                            "test_availability.py")}))


def census(key, live):
    need(read(SPEC, key) == config())
    directory = home() / "capacity"
    trace, status = [], {}
    if live:
        need(not OUTPUT.exists())
        directory.mkdir(mode=0o700, exist_ok=True)
    for i, year in enumerate(YEARS):
        term = span(year)
        uri = address(term, 1)
        body = http.request_one(directory, f"set-{i:03}-01", uri, live, trace)
        n, found, _ = validate(body, term, 1)
        need(n > 0 and len(found) == 1)
        types = {k: type(found[0].get(k)).__name__ for k in FIELDS}
        status[year] = dict(available=n, field_types=types)
        print("citation count", year, n, "fields observed", sum(z != "NoneType" for z in types.values()))
    http.verify_log(directory, trace)
    print("capacity", put(OUTPUT, pack(dict(spec=key, census=status, requests=trace)), live))


def run(args):
    if args == ["--plan"]:
        need(not OUTPUT.exists() and not (home() / "capacity").exists())
        print("protocol", put(SPEC, config()))
        return
    need(len(args) == 2 and args[0] in ("--counts", "--check") and re.fullmatch("[0-9a-f]{64}", args[1]))
    census(args[1], args[0] == "--counts")


if __name__ == "__main__":
    run(sys.argv[1:])
