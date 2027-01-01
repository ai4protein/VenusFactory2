"""Project only bibliographic identities, format flags and timing at enrollment."""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
FILE = "PreprintToPaper_MultipleVersions.csv"
SOURCE = "21ca39c6b37f4139a68d9785d3ea16ae91faf853c35d22b054aebbd99cc96a0b"
RECEIPT = "4fbaf830bb011b76e84997ca153b2bb73080b84cc9be89a86b1e8920a20ca7c2"
COLUMNS = tuple(b"biorxiv_" + key for key in (
    b"doi", b"title", b"authors", b"author_corresponding", b"author_corresponding_institution",
    b"submission_date", b"version", b"type", b"license", b"category", b"jatsxml", b"published_doi"))
STEMS = b"protein glycoprotein enzyme peptide immunoglobulin kinase protease phosphatase polymerase collagen".split()
TOPIC = frozenset(STEMS + [s + b"s" for s in STEMS] + [b"antibody", b"antibodies"])
NOTICE = frozenset(b"withdrawn withdrawal retracted retraction correction corrections corrigendum erratum errata".split())
MISSING = frozenset((b"", b"none", b"na", b"n/a", b"nan", b"null"))
ROLES = ("fit", "wave1", "wave2", "wave3", "wave4", "title", "byline")
MINIMUM = dict(zip(ROLES, (256, 128, 128, 128, 128, 256, 256), strict=True))
FIRST = ("versions", "dates", "fields", "notice", "topic", "duplicate", "history", "correspondent")
TOKEN = re.compile(rb"[a-z0-9]+|[\x80-\xff]+")
VENUE = re.compile(rb"10\.[0-9]{4,9}/[-._;()/:a-z0-9]+")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def digest(blob):
    return sha256(blob).hexdigest()


def pack(data):
    return (json.dumps(data, allow_nan=False, ensure_ascii=True, sort_keys=True,
                       separators=(",", ":")) + "\n").encode("ascii")


def vault():
    p = Path(os.environ["VF2_CITATION_CACHE"])
    require(p.is_absolute() and p.resolve() == p and p.is_dir() and
            not p.is_relative_to(HERE.parents[2]), "Expected a separate archive")
    return p


def read(path, pin=None):
    require(path.resolve() == path and path.is_file(), "Missing or redirected data")
    b = path.read_bytes()
    require(pin is None or digest(b) == pin, "Digest mismatch in " + path.name)
    return b


def fetch(path, pin):
    blob = read(path, pin)
    data = json.loads(blob)
    require(pack(data) == blob, "Noncanonical record")
    return data


def publish(path, body, create):
    require(path.resolve() == path and not path.is_symlink(), "Unexpected destination")
    if create:
        with path.open("xb") as f:
            require(f.write(body) == len(body), "Short write")
            f.flush()
            os.fsync(f.fileno())
    require(read(path) == body, "Different reconstruction of " + path.name)
    return digest(body)


def source():
    receipt = json.loads(read(HERE / "source.json", RECEIPT))
    raw = read(vault() / FILE, SOURCE)
    require(receipt["file"] == FILE and receipt["bytes"] == len(raw) == 36_471_178 and
            receipt["sha256"] == SOURCE and receipt["status"] == "received", "Wrong data release")
    for enc, position, reason in receipt["errors"]:
        try:
            raw.decode(enc)
        except UnicodeDecodeError as exc:
            require(exc.start == position and exc.reason == reason, "Different decoding failure")
        else:
            raise ValueError("Expected recorded encoding error")
    return raw


def columns(raw):
    """Unquote CSV fields losslessly. Outside ASCII the bytes have no linguistic interpretation."""
    stream = csv.reader(StringIO(raw.decode("latin-1"), newline=""), strict=True)
    require(tuple(n.encode("latin-1") for n in next(stream)) == COLUMNS, "CSV header")
    for row in stream:
        require(len(row) == len(COLUMNS), "CSV row width")
        yield tuple(x.encode("latin-1") for x in row)


def tokens(field):
    return TOKEN.findall(field.lower())


def personal(field):
    return digest(b"key|" + b" ".join(tokens(field)))


def indexed_title(field):
    """Historical ASCII alias plus reversible byte mapping. No guessed transliteration."""
    return field.decode("latin-1")


def present(field):
    return field.strip().lower() not in MISSING and bool(tokens(field))


def span(day):
    if date(2016, 1, 1) <= day < date(2019, 1, 1):
        return 1
    if date(2020, 1, 1) <= day < date(2023, 1, 1):
        return 2
    return None


@dataclass(frozen=True, slots=True)
class Version:
    deposit: bytes
    version: int
    day: date
    title: bytes
    byline: bytes
    correspondent: bytes
    article: bytes

    @classmethod
    def from_row(cls, row):
        dep, article = row[0], row[11].strip().lower()
        require(bool(re.fullmatch(rb"10\.1101/[0-9.]+", dep)), "Invalid preprint DOI")
        require(not article or VENUE.fullmatch(article), "Unrecognized article DOI")
        require(bool(re.fullmatch(rb"[1-9][0-9]?", row[6])), "Invalid version")
        require(bool(re.fullmatch(rb"\d{1,2}/\d{1,2}/\d{4}", row[5])), "Invalid date")
        month, day, year = map(int, row[5].split(b"/"))
        return cls(dep, int(row[6]), date(year, month, day), row[1], row[2], row[3], article)


def group(raw):
    records = defaultdict(list)
    for row in columns(raw):
        item = Version.from_row(row)
        records[item.deposit].append(item)
    return {k: sorted(v, key=lambda r: r.version) for k, v in records.items()}


def represent(versions, tag):
    """Retain neither the words nor the author strings. No comparison of outcomes."""
    ids = [r.version for r in versions]
    require(ids and ids == sorted(ids), "Version order")
    deposit = versions[0].deposit
    require(all(v.deposit == deposit for v in versions), "Mixed deposits")
    keys = set()
    for v in versions:
        links = [d.decode("ascii") for d in (v.deposit, v.article) if d]
        keys.update(tag(indexed_title(v.title), links, ()))
    require(keys and all(re.fullmatch(r"[dtra][0-9a-f]{64}", k) for k in keys), "Unrecognized alias")
    days = [x.day for x in versions]
    problem = []
    if len(ids) < 2 or ids != list(range(1, len(ids)+1)):
        problem.append("versions")
    if days != sorted(days) or not all(map(span, days)) or span(days[0]) != span(days[min(1, len(ids)-1)]):
        problem.append("dates")
    first = versions[0]
    words = {word for word in tokens(first.title) if word.isascii()}
    author = personal(first.correspondent)
    if (not all(present(v.title) and present(v.byline) for v in versions[:2])
            or not present(first.correspondent) or sum(w.isascii() for w in tokens(first.title)) < 4):
        problem.append("fields")
    if any(not NOTICE.isdisjoint(tokens(r.title)) for r in versions):
        problem.append("notice")
    if TOPIC.isdisjoint(words):
        problem.append("topic")
    return dict(key=digest(b"refresh28|order|" + deposit.lower()), keys=sorted(keys),
                day=days[min(1, len(days)-1)].isoformat(), correspondent=author,
                protein=bool(words.intersection((b"protein", b"proteins"))), problems=problem)


def eligible(rows, old):
    require(rows and len({x["key"] for x in rows}) == len(rows), "Duplicate work key")
    counts = Counter(k for r in rows for k in r["keys"])
    keep, flow, affected, matched = [], Counter(), Counter(), Counter()
    seen = set()
    for r in sorted(rows, key=lambda row: (row["day"], row["key"])):
        faults = list(r["problems"])
        if any(counts[k] > 1 for k in r["keys"]):
            faults.append("duplicate")
        history = [k for k, aliases in old.items() if not aliases.isdisjoint(r["keys"])]
        matched.update(history)
        if history:
            faults.append("history")
        if not faults:
            if r["correspondent"] in seen:
                faults.append("correspondent")
            else:
                seen.add(r["correspondent"])
                keep.append(r)
        affected.update(faults)
        flow[faults[0] if faults else "retained"] += 1
    require(len(keep) == flow["retained"] and sum(flow.values()) == len(rows), "Eligibility flow")
    require(set(affected) <= set(FIRST), "Unknown reason")
    return keep, dict(first={k: flow[k] for k in (*FIRST, "retained")},
                      affected={k: affected[k] for k in FIRST}, sources={k: matched[k] for k in old})


def assign(kept):
    require(kept == sorted(kept, key=lambda r: (r["day"], r["key"])), "Chronological order")
    require(len(set(r["correspondent"] for r in kept)) == len(kept), "Repeated correspondent")
    slots = {r: [] for r in ROLES}
    n = len(kept)
    cuts = [kept[(n*i+9)//10 - 1]["day"] for i in range(2, 7)] if n else []
    for row in kept:
        index = sum(row["day"] > end for end in cuts)
        if index == 5:
            index += int(len(slots["title"]) > len(slots["byline"]))
        slots[ROLES[index]].append(row)
    report = {}
    for name, rows in slots.items():
        report[name] = dict(works=len(rows), days=len({r["day"] for r in rows}),
                            protein=sum(r["protein"] for r in rows))
    unmet = [k for k in ROLES if len(slots[k]) < MINIMUM[k]]
    return {k: [r["key"] for r in rows] for k, rows in slots.items()}, dict(
        total=n, minimum=MINIMUM, sizes=report, unmet=unmet, sufficient=not unmet)
