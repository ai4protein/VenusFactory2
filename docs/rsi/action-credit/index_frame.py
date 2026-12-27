"""Bibliographic sampling ceiling. Only interpret the PubMed column."""
from collections import Counter
from datetime import datetime, timezone
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
PRIVATE = HERE.parents[3]/"index-frame-validation"
URL = "https://ftp.ncbi.nlm.nih.gov/gene/GeneRIF/generifs_basic.gz"


def require(value, reason):
    if not value:
        raise ValueError(reason)


def encoded(item):
    return (json.dumps(item, sort_keys=True, separators=(",", ":"))+"\n").encode()


def project(stream):
    header = next(stream, b"").lower().rstrip().split(b"\t")
    columns = [i for i, x in enumerate(header) if x.strip().startswith(b"pubmed")]
    require(len(columns) == 1, "Publication column missing or ambiguous")
    index = columns[0]
    publications = set()
    for row in stream:
        fields = row.split(b"\t", index+1)
        require(len(fields) == index+2, "Truncated publication column")
        for identifier in fields[index].split(b","):
            identifier = identifier.strip()
            require(re.fullmatch(rb"[1-9][0-9]{0,9}", identifier), "Invalid publication number")
            publications.add(identifier.decode("ascii"))
    require(publications, "Empty archive")
    return sorted(publications, key=int)


class Counted:
    def __init__(self, handle):
        self.handle = handle
        self.n = 0
        self.hash = sha256()

    def read(self, size):
        chunk = self.handle.read(size)
        self.hash.update(chunk)
        self.n += len(chunk)
        return chunk


def append(event):
    with (PRIVATE/"receipts.jsonl").open("ab") as stream:
        stream.write(encoded(dict(event, utc=datetime.now(timezone.utc).isoformat())))


def fetch():
    PRIVATE.mkdir(exist_ok=True)
    require(not PRIVATE.is_symlink(), "Indirect folder")
    path = PRIVATE/"publications.json"
    require(not path.exists(), "Previous projection exists")
    journal = PRIVATE/"receipts.jsonl"
    entries = journal.read_bytes().splitlines() if journal.exists() else []
    require(len(entries) % 2 == 0 and all(json.loads(line)["stage"] == "failed" for line in entries[1::2]),
            "Ambiguous or complete transfer")
    attempt = len(entries)//2+1
    require(attempt <= 3, "Transfer limit")
    event = dict(attempt=attempt, url=URL, stage="started")
    append(event)
    try:
        with urlopen(URL, timeout=120) as handle:
            require(handle.geturl() == URL and handle.status == 200, "Unexpected URL or HTTP status")
            event.update(status=handle.status, last_modified=handle.headers.get("Last-Modified"))
            counted = Counted(handle)
            with gzip.GzipFile(fileobj=counted) as f:
                ids = project(f)
            length = handle.headers.get("Content-Length")
            require(length is None or counted.n == int(length), "Incomplete transfer")
            event.update(bytes=counted.n, digest=counted.hash.hexdigest())
        data = encoded(ids)
        with path.open("xb") as output:
            output.write(data)
        event.update(stage="complete", unique=len(ids), projected=sha256(data).hexdigest())
    except Exception as error:
        event.update(stage="failed", error=type(error).__name__, status=getattr(error, "code", None))
        if type(error) is ValueError:
            event["reason"] = str(error) if str(error) in (
                "Publication column missing or ambiguous", "Truncated publication column",
                "Invalid publication number", "Empty archive", "Incomplete transfer") else "Other"
        raise
    finally:
        append(event)


def load_history():
    sys.path.insert(0, str(HERE.parent/"reset-study"))
    import past
    import reset_census as census
    old = past.exclusions()
    bound, years = census.eligibility.reconcile(old)
    require(bound == census.source.read(census.HERE/"identifiers.json"), "History allocation")
    require(census.p.digest((census.CACHE/"metadata.jsonl").read_bytes()) ==
            "2e7196d1e370bbadb51a6b9973fb61dde935d72ef6f2f81c700883905885dff8", "Retrieval log")
    previous = Counter()
    for _, row in census.rows(census.CACHE, years):
        previous[row["id"]] += 1
        past._aliases(row, old[1], old[2])
    require(previous.total() == bound["annual"] == 320600 and
            len(previous) == bound["unique"] == 312646, "History size")
    old[0].update(previous.keys())
    return old, past.fingerprint(old)


def prior():
    history, info = load_history()
    return history[0], info


def census():
    items = [json.loads(line) for line in (PRIVATE/"receipts.jsonl").read_bytes().splitlines()]
    require(len(items) in (2, 4, 6) and all(item["url"] == URL and item["attempt"] == j//2+1
                                          for j,item in enumerate(items)), "Incomplete source log")
    require([r["stage"] for r in items] == ["started","failed"]*(len(items)//2-1)
            + ["started","complete"], "Failed or interrupted transfer")
    projection = (PRIVATE/"publications.json").read_bytes()
    require(sha256(projection).hexdigest() == items[-1]["projected"], "Projection mismatch")
    ids = json.loads(projection)
    require(len(ids) == items[-1]["unique"] and ids == sorted(set(ids), key=int), "ID inventory")
    historical, info = prior()
    overlap = len(historical.intersection(ids))
    return dict(terms="Courtesy of the U.S. National Library of Medicine. Historical snapshot.",
                log=items, history=info, unique=len(ids), excluded=overlap, upper_bound=len(ids)-overlap)


if __name__ == "__main__":
    if sys.argv[1:] == ["--fetch"]:
        fetch()
    else:
        require(not sys.argv[1:], "Unknown command")
        target = HERE/"index_capacity.json"
        result = census()
        if not target.exists():
            with target.open("xb") as stream:
                stream.write(encoded(result))
        require(target.read_bytes() == encoded(result), "Changed inventory")
        print({k:result[k] for k in ("unique", "excluded", "upper_bound")})
