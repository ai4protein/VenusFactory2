"""Aggregate article inventory. No retrieval, model assessment or topic names."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import sys
import time
from urllib.request import build_opener, Request
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PRIOR = HERE.parents[1]/"decision-signal"/"availability"
sys.path[:0] = [str(PRIOR), str(ROOT)]
import aliases
import audit
import title_keys
from inventory import Direct

ARCHIVE = "https://pmc-oa-opendata.s3.amazonaws.com/PMC5502361.1/bax040_Supp.zip"
DIGEST = "5ab00c920b5e79f8647747cf6fe10a823d2a29a3b081c48f2f515d99bf5e8311"
PLAN = "f54db2d9e50ab3db3943685d1b53c08541de0e56a48a79f622b7ca813fc48abe"
SOURCES = {"a": (71055, 4044), "b": (102408, 5862)}
PRIVATE = ROOT.parent/"lineage-validation"/"citation-audit-private"
LOG = ROOT.parent/"lineage-validation"/"mottin-availability.jsonl"
check = title_keys.check


def log(**data):
    with LOG.open("a", encoding="utf8", newline="\n") as stream:
        print(json.dumps(dict(at=datetime.now(timezone.utc).isoformat(), **data), sort_keys=True),
              file=stream)


def roster(raw):
    check(len(raw) == 420380 and sha256(raw).hexdigest() == DIGEST)
    out = {}
    with ZipFile(io.BytesIO(raw)) as archive:
        for key, (size, expected) in SOURCES.items():
            item, = [i for i in archive.infolist()
                     if i.filename.startswith("Supplementary_File_4-"+key+"_")
                     and i.filename.endswith("Qrel.txt")]
            check(item.file_size == size)
            lines = archive.read(item).splitlines()
            check(lines[0].startswith(b"## format details on:") and len(lines) == expected+1)
            pairs = set()
            for line in lines[1:]:
                match = re.match(rb"^\s*([0-9]+)\s+\S+\s+([1-9][0-9]{5,7})\s", line)
                check(match is not None)
                pairs.add((int(match[1]), match[2].decode("ascii")))
            out[key] = pairs
    out["union"] = out["a"] | out["b"]
    return out


def acquire(live):
    path = PRIVATE/"pairs.json"
    if live and not path.exists():
        log(request=ARCHIVE, plan=PLAN, action="anonymous_pairs")
        try:
            req = Request(ARCHIVE, headers={"User-Agent": "VF-BibliographicAudit/1.0"})
            with build_opener(Direct).open(req, timeout=50) as res:
                check(res.status == 200 and res.url == ARCHIVE)
                groups = roster(res.read(420381))
            body = title_keys.binary({key: sorted(v) for key, v in groups.items()})
            with path.open("xb") as stream:
                stream.write(body)
        except Exception as exc:
            log(error=type(exc).__name__, status=getattr(exc, "code", None))
            raise
        log(status=200, sha256=DIGEST, projection=sha256(body).hexdigest())
    data = path.read_bytes()
    return {k: set(map(tuple, rows)) for k, rows in json.loads(data).items()}, sha256(data).hexdigest()


def history():
    # Redirect only the data directory attributes of the versioned audit scripts.
    audit.HERE = aliases.HERE = ROOT.parent/"pm-roster"
    ids, names = audit.universe()
    frozen = json.loads((PRIOR/"roster.json").read_bytes())
    check(audit.f.h.roster_hash(ids) == frozen["prior_sha256"] and
          sha256(b"".join(sorted(names))).hexdigest() == frozen["titles_sha256"])
    rows = audit.inputs()
    check((aliases.HERE/"metadata.jsonl").read_bytes() ==
          (PRIOR/"metadata.jsonl").read_bytes().replace(b"\r\n", b"\n"))
    known, _ = aliases.load()
    ids.update(str(p) for column in rows.values() for _, p in column)
    names.update(known.values())
    return ids, names


def titles(papers, live):
    known = {}
    for index in range(0, len(papers), 1000):
        group = papers[index:index+1000]
        page = index//1000
        dest = PRIVATE/("page-"+str(page))
        stamp = title_keys.old._request_hash(group)
        if live and not dest.exists():
            log(request=stamp, page=page, requested=len(group))
            try:
                body, n = title_keys.request(group)
                with dest.open("xb") as stream:
                    stream.write(body)
            except Exception as exc:
                log(error=type(exc).__name__, page=page, status=getattr(exc, "code", None))
                raise
            log(page=page, received=n, projection=sha256(body).hexdigest())
            time.sleep(1)
        raw = dest.read_bytes()
        response = json.loads(raw)
        check(set(response) <= set(group) and raw == title_keys.binary(response))
        for pid, value in response.items():
            if value is not None:
                digest = bytes.fromhex(value)
                check(len(digest) == 32 and digest.hex() == value)
                known[pid] = digest
    return known


def components(pairs):
    owners = defaultdict(set)
    for q, pid in pairs:
        owners[pid].add(q)
    sets = {q: {q} for q, _ in pairs}
    for nodes in owners.values():
        union = set().union(*(sets[q] for q in nodes))
        for q in union:
            sets[q] = union
    return {q: min(group) for q, group in sets.items()}


def report(pairs, exclusions, graph):
    raw = {q for q, _ in pairs}
    live = Counter(q for q, p in pairs if exclusions[p] == "eligible")
    counts = Counter(exclusions[p] for _, p in pairs)
    group = components(pairs)
    sizes = Counter(group.values())
    checks = {}
    for minimum in (1, 3, 6, 9, 18, 36, 90):
        linked = Counter(graph[q] for q in raw if live[q] >= minimum)
        checks[str(minimum)] = dict(n=sum(linked.values()), components=len(linked),
                                    largest=max(linked.values(), default=0))
    return dict(questions=len(raw), pairs=len(pairs), papers=len({p for _, p in pairs}),
                raw_components=len(sizes), largest=max(sizes.values()),
                exclusions=dict(counts), at_least=checks)


def run(live=False):
    check(sha256((HERE/"PROTOCOL.md").read_bytes().replace(b"\r\n", b"\n")).hexdigest() == PLAN)
    if live:
        PRIVATE.mkdir(exist_ok=True)
    banks, projection = acquire(live)
    check(banks["a"] | banks["b"] == banks["union"])
    ids, names = history()
    frequency = Counter(p for q, p in banks["union"])
    pending = sorted((p for p, n in frequency.items() if n == 1 and p not in ids), key=int)
    known = titles(pending, live)
    repeated = Counter(known.values())
    excluded = {}
    for pid, n in frequency.items():
        if pid in ids:
            key = "history"
        elif n > 1:
            key = "shared"
        elif pid not in known:
            key = "missing"
        elif known[pid] in names:
            key = "historical_title"
        elif repeated[known[pid]] > 1:
            key = "duplicate_title"
        else:
            key = "eligible"
        excluded[pid] = key
    graph = components(banks["union"])
    return dict(plan=PLAN, archive=DIGEST, projection=projection, historical_ids=len(ids),
                historical_titles=len(names), title_queries=len(pending), recovered=len(known),
                shared_papers=sum(n > 1 for n in frequency.values()),
                both_categories=len(banks["a"] & banks["b"]),
                banks={k: report(v, excluded, graph) for k, v in banks.items()})


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", action="store_true")
    args = parser.parse_args()
    try:
        result = run(args.collect)
        path = PRIVATE/"counts.json"
        if args.collect and not path.exists():
            with path.open("x", encoding="utf8", newline="\n") as stream:
                print(json.dumps(result, indent=2, sort_keys=True), file=stream)
        check(result == json.loads(path.read_bytes()))
        print(result)
    except Exception as exc:
        if args.collect:
            log(stopped=type(exc).__name__)
        raise
