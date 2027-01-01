"""Independent CSV, inclusion and date allocation checks. No version change labels."""
from bisect import bisect_left
from collections import Counter, defaultdict
import datetime as dt
from hashlib import sha256
from itertools import groupby, zip_longest
import re

from versions import COLUMNS, FIRST, MINIMUM, ROLES, require

TERMS = set(b"""protein proteins glycoprotein glycoproteins enzyme enzymes peptide peptides
antibody antibodies immunoglobulin immunoglobulins kinase kinases protease proteases phosphatase
phosphatases polymerase polymerases collagen collagens""".split())
NOTICES = set(b"correction corrections retraction retracted withdrawal withdrawn corrigendum errata erratum".split())
FIELD = re.compile(rb'(?:"((?:[^"]|"")*)"|([^,\r\n"]*))(,|\r\n?|\n|\Z)')


def rows(data):
    """Read directly from bytes, allowing doubled quotation marks and quoted newlines."""
    start, current, header = 0, [], False
    while start < len(data):
        match = FIELD.match(data, start)
        require(match and match.end() > start, "Malformed field")
        quoted, literal, mark = match.groups()
        current.append(literal if quoted is None else quoted.replace(b'""', b'"'))
        start = match.end()
        if mark == b"," and start < len(data):
            continue
        if mark == b",":
            current.append(b"")
        if header:
            require(len(current) == 12, "Incomplete row")
            yield tuple(current)
        else:
            require(tuple(current) == COLUMNS, "Wrong source schema")
            header = True
        current = []
    require(header and not current, "Unfinished file")


def _kind(c):
    if c > 127:
        return 2
    return int(48 <= c <= 57 or 65 <= c <= 90 or 97 <= c <= 122)


def pieces(value):
    return tuple(bytes(g).lower() for k, g in groupby(value, key=_kind) if k)


def _exists(v):
    return v.strip().lower() not in (b"", b"n/a", b"na", b"none", b"nan", b"null") and bool(pieces(v))


def regroup(data, standard):
    out = defaultdict(list)
    for new, previous in zip_longest(rows(data), standard):
        require(new is not None and new == previous, "CSV disagreement")
        out[new[0]].append(new)
    return out


def record(lines, tag):
    """Recover fields, time and aliases from source tuples, without using version objects."""
    series = sorted(lines, key=lambda line: int(line[6]))
    counts = Counter(int(x[6]) for x in lines)
    days = []
    aliases = set()
    clean = True
    for row in series:
        mm, dd, yyyy = row[5].split(b"/")
        days.append(dt.date(int(yyyy), int(mm), int(dd)))
        title = row[1].decode("iso-8859-1")
        aliases.update(tag(title, (), ()))
        for raw in (row[0], row[-1]):
            if raw.strip():
                aliases.update(tag("", [raw.strip().decode("ascii").lower()], ()))
        if NOTICES.intersection(pieces(row[1])):
            clean = False
    first = series[0]
    other = min(1, len(lines)-1)
    words = pieces(first[1])
    same = days[0].year <= 2018 and days[other].year <= 2018 or days[0].year >= 2020 and days[other].year >= 2020
    valid = all(d.year in {2016, 2017, 2018, 2020, 2021, 2022} for d in days)
    tested = {
        "versions": len(lines) >= 2 and min(counts) == 1 and max(counts) == len(lines) == len(counts),
        "dates": valid and same and all(a <= b for a, b in zip(days, days[1:])),
        "fields": (all(_exists(r[j]) for r in series[:2] for j in (1, 2)) and _exists(first[3])
                   and len([x for x in words if max(x) < 128]) >= 4),
        "notice": clean,
        "topic": bool(TERMS.intersection(words)),
    }
    return dict(key=sha256(b"refresh28|order|" + first[0]).hexdigest(), keys=sorted(aliases),
                day=str(days[other]), correspondent=sha256(b"key|" + b" ".join(pieces(first[3]))).hexdigest(),
                protein=b"protein" in words or b"proteins" in words,
                problems=[k for k, good in tested.items() if not good])


def verify(items, history, roster, flow, result):
    """Use an alias index, per-author minima and ranks of the first article on each date."""
    def order(r):
        return r["day"], r["key"]

    index = defaultdict(list)
    for i, item in enumerate(items):
        for k in item["keys"]:
            index[k].append(i)
    duplicates = {i for found in index.values() if len(found) > 1 for i in found}
    old = {src: {i for k in keys for i in index.get(k, ())} for src, keys in history.items()}
    seen = set().union(*old.values())
    status = []
    names = defaultdict(list)
    for i, item in enumerate(items):
        reasons = list(item["problems"])
        if i in duplicates:
            reasons.append("duplicate")
        if i in seen:
            reasons.append("history")
        status.append(reasons)
        if not reasons:
            names[item["correspondent"]].append(i)
    for ids in names.values():
        first = min(ids, key=lambda j: order(items[j]))
        for j in ids:
            if j != first:
                status[j].append("correspondent")
    all_hits = Counter(k for entry in status for k in entry)
    removed = Counter(entry[0] if entry else "retained" for entry in status)
    require(flow == dict(first={k: removed[k] for k in (*FIRST, "retained")},
                         affected={k: all_hits[k] for k in FIRST},
                         sources={k: len(v) for k, v in old.items()}), "Exclusion disagreement")
    work = sorted((r for i, r in enumerate(items) if not status[i]), key=order)
    dates = [r["day"] for r in work]
    parts = {key: [] for key in ROLES}
    later = []
    for item in work:
        before = bisect_left(dates, item["day"])
        role = next((j for j in range(5) if before*10 < (j+2)*len(work)), None)
        if role is None:
            later.append(item)
        else:
            parts[ROLES[role]].append(item)
    parts["title"], parts["byline"] = later[::2], later[1::2]
    require(len(work) == len(names), "Repeated author")
    sizes = {}
    for key in ROLES:
        group = parts[key]
        sizes[key] = dict(works=len(group), protein=sum(r["protein"] for r in group),
                          days=len(set(r["day"] for r in group)))
        require(roster[key] == [r["key"] for r in group], "Order changed")
    missing = [k for k in ROLES if MINIMUM[k] > sizes[k]["works"]]
    require(result == dict(minimum=MINIMUM, total=len(work), sizes=sizes,
                           unmet=missing, sufficient=not missing), "Assignment counts")
