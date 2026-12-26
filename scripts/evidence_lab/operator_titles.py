"""Read the frozen UPCLASS PMID/title cache, without importing cache code.

The title screen has no access to subject labels or split assignments. The
caller should include the summary digest in its independent input manifest.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlencode


PLAN = "8d3df89d3bd986ea4b1ac1bba9519d5eb042f15f9dd5e9f08f62eb8339a7b84e"
ROSTER = "a075dd6dd0057d047254a7263fbcde21a02be9d89938a6ad1aff6141df5ea726"
ENDPOINT = "https://www.ebi.ac.uk/europepmc/webservices/rest/searchPOST"
POPULATION, BATCH = 158114, 1000
REASONS = ("not_returned", "empty_title", "historical_title", "mgi_title", "duplicate_title")


def _check(condition, message):
    if not condition:
        raise ValueError(message)


def _read(path, expected=None):
    _check(path.is_file() and not path.is_symlink(), "Missing or indirect title input")
    data = path.read_bytes()
    if expected is not None:
        _check(sha256(data).hexdigest() == expected, "Changed title input digest")
    return data


def _directory(path):
    _check(path.is_dir() and not path.is_symlink()
           and not getattr(path, "is_junction", lambda: False)(), "Indirect or missing cache directory")
    return path


def _dump(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                       allow_nan=False)+"\n").encode("utf8")


def _load(data):
    value = json.loads(data)
    _check(_dump(value) == data, "Noncanonical or duplicate JSON fields")
    return value


def _normal(title):
    _check(type(title) is str, "Invalid title")
    text = unicodedata.normalize("NFKC", title).casefold()
    return " ".join(re.findall(r"[^\W_]+", text))


def _roster_hash(ids):
    return sha256(("\n".join(ids)+"\n").encode("ascii")).hexdigest()


def _title_hash(name):
    return sha256(name.encode("utf8")).digest()


def _history(folder, sources):
    base = _directory(folder.parent/"mgi-screening-validation")
    blocks = _directory(base/"historical-private")
    notes = _load(_read(base/"title_history.json", sources["historical_titles"]))
    previous = set()
    for name in notes["order"]:
        _check(re.fullmatch("[a-z_0-9]+", name), "Invalid history layer")
        layer = notes["layers"][name]
        raw = _read(blocks/(name+".bin"), layer["sha256"])
        n = len(previous)
        _check(len(raw) == layer["distinct"]*32, "Historical key count")
        previous.update(raw[i:i+32] for i in range(0, len(raw), 32))
        _check(len(previous)-n == layer["new"], "Historical increment")
    union = sha256()
    for key in sorted(previous):
        union.update(key)
    _check(len(previous) == notes["unique"] == 1599658 and union.hexdigest() == notes["digest_sha256"],
           "Historical title union")
    pages = _directory(base/"title_pages")
    roster = _load(_read(base/"roster-private.json", sources["mgi_roster"]))
    ids = sorted(roster["train"] + roster["test"], key=int)
    plan = _load(_read(base/"title_plan.json", sources["mgi_plan"]))
    ledger = _read(base/"title_requests.jsonl", sources["mgi_receipts"])
    events = [_load(line) for line in ledger.splitlines(keepends=True)]
    _check(len(ids) == len(set(ids)) == 8126 and plan["batch_size"] == 150 and
           len(events) == plan["pages"]*2 == 110, "Incomplete MGI roster")
    extra = set()
    for j, event in enumerate(events[1::2]):
        _check(event["phase"] == "success" and event["page"] == j
               and event["plan"] == sources["mgi_plan"], "Incorrect MGI receipt")
        names = _load(_read(pages/f"{j:04d}.json", event["projection"]))
        _check(set(names) == set(ids[150*j:150*(j+1)]), "Unexpected MGI title projection")
        for value in names.values():
            title = _normal(value)
            _check(title, "Missing MGI title")
            extra.add(_title_hash(title))
    _check(len(extra) == 8126 and len(previous & extra) == 3, "MGI title coverage")
    return previous, extra


def _request_hash(group):
    query = "SRC:MED AND ("+" OR ".join("EXT_ID:"+pid for pid in group)+")"
    encoded = urlencode([("query", query), ("pageSize", len(group)), ("resultType", "lite"),
                         ("format", "json")])
    return sha256(("POST\n"+ENDPOINT+"\n"+encoded).encode("ascii")).hexdigest()


def _collect(folder, ids, plan):
    directory = _directory(folder/"pages-private")
    ledger = _read(folder/"requests.jsonl")
    events = [_load(line) for line in ledger.splitlines(keepends=True)]
    lock = _load(_read(folder/"lock.json"))
    _check(lock["plan"] == PLAN and len(events) % 2 == 0, "Lock or partial ledger")
    last = datetime.fromisoformat(lock["at"])
    index = attempt = 0
    names = {}
    for start, end in zip(events[::2], events[1::2], strict=True):
        group = ids[BATCH*index:BATCH*(index+1)]
        attempt += 1
        _check(group and start["page"] == index and start["attempt"] == attempt <= 3 and
               start["phase"] == "request" and start["plan"] == PLAN
               and start["request"] == plan["requests"][index] == _request_hash(group)
               and start["requested"] == len(group) and all(end.get(k) == v for k, v in start.items()
                                                             if k != "phase"), "Request identity")
        finished = datetime.fromisoformat(end["finished"])
        _check(last <= datetime.fromisoformat(start["at"]) <= finished, "Out-of-order request")
        last = finished
        if end["phase"] == "failure":
            _check(end.get("retryable") is True and end.get("error"), "Retry after terminal failure")
            continue
        _check(end["phase"] == "success" and end["status"] == 200 and
               re.fullmatch("[a-f0-9]{64}", end["response_sha256"]) and
               0 < end["bytes"] <= 16_000_000, "Malformed title receipt")
        page = _load(_read(directory/f"{index:04d}.json"))
        projection = page["titles"]
        _check(set(page) == {"receipt", "titles"} and _dump(page["receipt"]) == _dump(end)
               and type(projection) is dict and projection.keys() <= set(group)
               and len(projection) == end["returned"] > 0
               and sha256(_dump(projection)).hexdigest() == end["projection"], "Title projection changed")
        if not index:
            _check(_read(folder/"first.json") == _dump(end) and len(projection) == len(group),
                   "Incomplete first batch")
        names.update((p, _normal(t)) for p, t in projection.items())
        index += 1
        attempt = 0
    _check(attempt == 0 and index == plan["pages"] == (len(ids)+BATCH-1)//BATCH and
           {p.name for p in directory.iterdir()} == {f"{i:04d}.json" for i in range(index)},
           "Incomplete or extraneous title pages")
    return names, dict(pages=index, attempts=len(events)//2, ledger_sha256=sha256(ledger).hexdigest(),
                       plan=PLAN)


def _screen(ids, names, previous, mgi):
    # Count collisions on the entire roster before filtering historical matches.
    duplicates = Counter(v for v in names.values() if v)
    reasons, accepted = {}, {}
    all_counts = Counter({reason: 0 for reason in REASONS})
    first = all_counts.copy()
    for pid in ids:
        title = names.get(pid)
        if not title:
            flags = ["empty_title" if pid in names else "not_returned"]
        else:
            flags = []
            key = _title_hash(title)
            if key in previous:
                flags.append("historical_title")
            if key in mgi:
                flags.append("mgi_title")
            if duplicates[title] > 1:
                flags.append("duplicate_title")
        if flags:
            reasons[pid] = flags
            all_counts.update(flags)
            first[flags[0]] += 1
        else:
            accepted[pid] = title
    local = dict(kept=list(accepted), omitted=reasons)
    stats = dict(requested=len(ids), returned=len(names), nonempty=sum(duplicates.values()),
                 distinct_nonempty=len(duplicates), duplicate_sets=sum(n > 1 for n in duplicates.values()),
                 all_reasons=dict(all_counts), first_reason=dict(first), retained=len(accepted),
                 retained_sha256=_roster_hash(accepted), exclusions_sha256=sha256(_dump(local)).hexdigest())
    return accepted, local, stats


def records(folder):
    """Return eligible normalized titles by decimal PMID and verified counts/digests only."""
    folder = _directory(Path(folder))
    post = _directory(folder/"post")
    plan = _load(_read(post/"plan.json", PLAN))
    _check(plan["mode"] == "post" and plan["endpoint"] == ENDPOINT and plan["resultType"] == "lite"
           and plan["unicode"] == unicodedata.unidata_version and len(plan["requests"]) == plan["pages"]
           and plan["batch_size"] == BATCH and plan["exclusions"] == list(REASONS),
           "Unexpected title plan")
    ids = _load(_read(folder/"roster-private.json"))
    _check(type(ids) is list and all(type(p) is str and re.fullmatch("[1-9][0-9]{0,8}", p) for p in ids)
           and len(ids) == len(set(ids)) == plan["n"] == POPULATION and ids == sorted(ids, key=int)
           and _roster_hash(ids) == plan["roster_sha256"] == ROSTER, "Incorrect eligible PMID roster")
    names, receipt = _collect(post, ids, plan)
    accepted, local, stats = _screen(ids, names, *_history(folder, plan["sources"]))
    _check(_read(post/"exclusions-private.json") == _dump(local), "Changed title exclusions")
    stats.update(receipt)
    _check(_read(post/"summary.json") == _dump(stats), "Inconsistent title summary")
    return accepted, stats
