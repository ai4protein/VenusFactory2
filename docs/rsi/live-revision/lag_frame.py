"""Count public bibliographic records. Project only the 2018 schema sample."""
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
LINKS = HERE.parent/"version-links"
sys.path.insert(0, str(LINKS))
from reader import address, digest, events, request, require, save, wire
from acquire import project

PRIVATE = HERE.parents[3]/"lag-validation"
PROBES = PRIVATE/"schema"
YEARS = (2022, 2023, 2024, 2025)


def phrase(start, end):
    return f"SRC:MED AND (TITLE:protein OR TITLE:proteins) AND FIRST_PDATE:[{start} TO {end}]"


def count(obj):
    number = obj["hitCount"]
    require(type(number) is int and number >= 0, "count")
    return number


def schema(obj):
    sample = obj["resultList"]["result"]
    require(len(sample) == min(count(obj), 10), "sample size")
    refs, fields = set(), Counter()
    for item in sample:
        row = project(item, "MED")
        fields.update(k for k in item if "date" in k.lower() and item.get(k))
        refs.update([digest(row["number"]), row["doi"], row["title"]])
        refs.update(digest(k.casefold()) for k in row["links"]+row["others"])
    return dict(records=len(sample), fields=dict(fields), fingerprints=sorted(refs-{""}))


def run(live=False):
    counts = {}
    for y in YEARS:
        query = phrase(f"{y}-01-01", f"{y}-12-31")
        counts[str(y)] = request(PROBES, f"n-{y}", address(query, "idlist", 1), count, live)
    url = address(phrase("2018-01-01", "2018-01-07"), "core", 10)
    sample = request(PROBES, "sample", url, schema, live)
    result = dict(counts=counts, fields=sample["fields"], sampled=sample["records"],
                  exclusion=digest(wire(sample["fingerprints"])), events=events(PROBES))
    save(HERE/"lag_frame.json", result)
    print(counts, sample["fields"], sample["records"], flush=True)
    return result, set(sample["fingerprints"])


if __name__ == "__main__":
    require(sys.argv[1:] in ([], ["--live"]), "arguments")
    run(bool(sys.argv[1:]))
