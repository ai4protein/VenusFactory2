"""Collect only a PubMed ID inventory until the record projection is run."""
import calendar
from hashlib import sha256
import json
from pathlib import Path

from scripts.evidence_lab import fetch_mesh_records as source

HERE = Path(__file__).resolve().parent
CACHE = HERE.parents[3] / "salience-validation"
PLAN = "1667845cae46657368c2a068aad098338bae6f2c1800cb3a70720a4208f3ee8c"
YEARS = (2011, 2016)


def require(ok, problem):
    if not ok:
        raise ValueError(problem)


def start():
    require(sha256((HERE / "SAMPLING.md").read_bytes().replace(b"\r\n", b"\n")).hexdigest() == PLAN,
            "acquisition plan")
    require((CACHE / "history.json").is_file(), "verify history first")


def search(year, month):
    if month:
        last = calendar.monthrange(year, month)[1]
        period = f"{year}/{month:02d}/01:{year}/{month:02d}/{last}"
    else:
        period = str(year)
    path = CACHE / f"{year}-{month:02d}.json"
    if not path.exists():
        params = dict(retmode="json", term=source.QUERY.format(period=period),
                      retmax=9999 if month else 0)
        def project(raw):
            obj = json.loads(raw)["esearchresult"]
            return dict(period=period, total=int(obj["count"]), ids=obj["idlist"])
        data = source.fetch(CACHE, "esearch", params, project)
        source.save(path, source.encoded(data))
    page = source.read(path)
    require(page["period"] == period and len(set(page["ids"])) == len(page["ids"]) ==
            (page["total"] if month else 0), "incomplete monthly results")
    require(all(i.isascii() and i.isdecimal() and not i.startswith("0") for i in page["ids"]),
            "noncanonical PMID")
    return page


def collect():
    start()
    for year in YEARS:
        annual = search(year, 0)["total"]
        print(year, "annual", annual, flush=True)
        ids = sorted(set().union(*(search(year, m)["ids"] for m in range(1, 13))), key=int)
        require(len(ids) == annual, "annual union")
        source.save(CACHE / f"{year}-ids.json", source.encoded(ids))
        print(year, len(ids), "reconciled", flush=True)


if __name__ == "__main__":
    collect()
