"""Blind, in-memory article screening. No training outcomes are opened here."""
from collections import Counter
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from urllib.request import build_opener
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
RELATED = HERE.parent / "curation-choice"
sys.path.insert(0, str(RELATED))
from corpus import Direct, records as parse, normalize, EXPECTED
from corpus import need as require, sha as digest, pack, save
sys.path.pop(0)

TRAIN = "https://zenodo.org/records/4955411/files/drugprot-gs.zip?download=1"
SHA = "941e4d62f3719e8c87bf5eb6baedcfa81cd09c491d223505277e215d6c142f12"
INDEX = "training/drugprot_training_abstracs.tsv"
PRIOR = "https://raw.githubusercontent.com/ncbi-nlp/BC6PM/master/PMtask_json.zip"
PIN = "a5e23a65882c44dc422cb62ac6afd0bba0f9fa1144ea6f828233d72c5f0d31bc"
LIST = "93a9c61101cabc542521daef2640c58dd9c0b3558386bf20ce5a59f1c6278b82"


def audit(path):
    def record(item):
        with path.open("ab") as f:
            f.write(pack(item) + b"\n")
    return record


def get(key, url, pin, record):
    record(dict(source=key, state="begin"))
    try:
        with build_opener(Direct).open(url, timeout=60) as response:
            require(response.status == 200 and response.url == url)
            body = response.read(12_000_001)
        checksum = digest(body)
        record(dict(source=key, size=len(body), checksum=checksum, state="received"))
        require(checksum == pin)
        return body
    except Exception as exc:
        record(dict(source=key, state="failed", kind=type(exc).__name__,
                    code=getattr(exc, "code", None)))
        raise RuntimeError("Pinned literature file unavailable: " + key) from None


def article_id(key):
    require(type(key) is str and re.fullmatch("[1-9][0-9]{0,8}", key))
    return key


def records(archive):
    require(digest(archive) == SHA)
    with ZipFile(BytesIO(archive)) as z:
        raw = z.read(INDEX)
    rows = [r.split("\t") for r in raw.decode("utf-8").splitlines() if r.strip()]
    require(all(len(r) == 3 for r in rows))
    require(len({article_id(r[0]) for r in rows}) == len(rows) > 0)
    return rows


def prior(record):
    manifest = (RELATED / "sources.json").read_bytes()
    require(digest(manifest) == LIST)
    info = json.loads(manifest)
    ids, names = set(), set()

    def register(number, title):
        ids.add(article_id(number))
        if normalize(title):
            names.add(normalize(title))

    for key in EXPECTED:
        refs = info["files"][key]
        data = get(key, info["base"] + refs["path"], refs["sha256"], record)
        for article in parse(key, data.decode("utf-8")):
            register(article.pid, article.title)
    archive = get("bc6", PRIOR, PIN, record)
    with ZipFile(BytesIO(archive)) as z:
        for split, count in [("Training", 4082), ("Test", 1427)]:
            obj = json.loads(z.read("PMtask_Triage_" + split + "Set.json"))
            docs = obj["documents"] if type(obj) is dict else obj
            require(len(docs) == count)
            for doc in docs:
                titles = [p["text"] for p in doc["passages"]
                          if p["infons"]["type"].casefold() == "title"]
                require(len(titles) == 1)
                register(doc["id"], titles[0])
    return ids, names


def include(rows, previous):
    ids, titles = previous
    a, b = [Counter(normalize(r[i]) for r in rows) for i in (1, 2)]
    kept, removed = [], Counter()
    for num, title, body in rows:
        t, x = normalize(title), normalize(body)
        if not t or not x:
            removed["empty"] += 1
        elif a[t] > 1 or b[x] > 1:
            removed["duplicate"] += 1
        elif num in ids:
            removed["previous_id"] += 1
        elif t in titles:
            removed["previous_heading"] += 1
        else:
            kept.append(num)
    return kept, dict(removed)


def group(rows, selected, found):
    keys = set(selected)
    require(set(found) <= keys and len(keys) == len(selected))
    codes, dates = {}, []
    for num, _, _ in rows:
        if num not in found:
            dates.append(None)
            continue
        year, venue = found[num]
        require(type(year) is int and 1800 <= year <= 2026 and type(venue) is str and venue.strip())
        dates.append([year, codes.setdefault(venue, len(codes))])
    require(sum(d is not None for d in dates) == len(found))
    return dates


def census(rows, record, lookup):
    previous = prior(record)
    selected, removed = include(rows, previous)
    found = lookup(selected, record)
    dates = group(rows, selected, found)
    groups = Counter(item[1] for item in dates if item)
    counts = Counter(item[0] for item in dates if item)
    require(len(found) > 0)
    return dict(records=len(rows), previous_ids=len(previous[0]), previous_names=len(previous[1]),
                removed=removed, sought=len(selected), missing=len(selected)-len(found),
                retained=len(found), years=dict(sorted(counts.items())),
                journals=len(groups), largest=max(groups.values())), dates


def prepare(root):
    import calendar_lookup
    root.mkdir()
    log = root / "acquisition.jsonl"
    record = audit(log)
    try:
        rows = records(get("training", TRAIN, SHA, record))
        info, dates = census(rows, record, calendar_lookup.lookup)
        print(info)
        pins = dict(dates=save(root / "calendar.json", dates),
                    counts=save(root / "coverage.json", info), events=digest(log.read_bytes()))
        print(save(root / "sampling.lock", pins))
    except Exception as exc:
        record(dict(state="incomplete", kind=type(exc).__name__))
        raise RuntimeError("Incomplete inventory") from None


if __name__ == "__main__":
    require(len(sys.argv) == 2)
    prepare(Path(sys.argv[1]))
