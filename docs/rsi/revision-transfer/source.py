"""Minimal projections of dated preprint index records. Never emit the paper text."""
from __future__ import annotations

from datetime import date, timedelta
import hashlib
import html
import json
from pathlib import Path
import re
import unicodedata


AREA = Path(__file__).resolve().parent
REPO = AREA.parents[2]
SUBJECTS = ("bioinformatics", "cancer_biology")
TOPIC = frozenset(("protein", "proteins"))
STEMS = "protein glycoprotein enzyme peptide immunoglobulin kinase protease phosphatase polymerase collagen".split()
SCOPE = frozenset(STEMS + [x+"s" for x in STEMS] + ["antibody", "antibodies"])
ORIGIN = "https://api.biorxiv.org/details/biorxiv/"
PAGE_LIMIT = 2_000_000


def require(test, reason="inconsistent metadata"):
    if not test:
        raise ValueError(reason)


def encoded(item):
    return (json.dumps(item, ensure_ascii=True, allow_nan=False, sort_keys=True,
                       separators=(",", ":"))+"\n").encode("ascii")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def fingerprint(value):
    return sha(value.encode("utf-8"))


def number(v):
    require(type(v) in (str, int) and re.fullmatch("[0-9]{1,8}", str(v)), "invalid counter")
    return int(v)


def periods():
    for year in (2019, 2020, 2023, 2024, 2025, 2026):
        for month in (1, 4, 7, 10):
            begin = date(year, month, 1)
            if year == 2020 and month > 6:
                continue
            end = (date(year+1, 1, 1) if month == 10 else date(year, month+3, 1))-timedelta(days=1)
            for category in SUBJECTS:
                yield category, begin.isoformat(), end.isoformat()


def url(span, cursor):
    category, start, end = span
    require(span in set(periods()) and type(cursor) is int and 0 <= cursor < 5000)
    return f"{ORIGIN}{start}/{end}/{cursor}/json?category={category}"


def clean(text):
    return re.sub(r"</?[A-Za-z][^<>]{0,256}>", " ", html.unescape(text))


def words(value):
    require(type(value) is str)
    plain = unicodedata.normalize("NFKC", value).casefold()
    return re.findall(r"[^\W_]+", plain, re.UNICODE)


def titles(raw):
    tags = set()
    for text in {raw, clean(raw)}:
        normalized = " ".join(words(text))
        ascii_name = " ".join(re.findall("[a-z0-9]+", text.lower()))
        if normalized:
            tags.update({"t"+fingerprint(normalized), "r"+fingerprint("title/"+normalized)})
        if ascii_name:
            tags.add("a"+fingerprint(ascii_name))
    return sorted(tags)


def doi(text):
    require(type(text) is str)
    name = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", text.strip().casefold())
    require(0 < len(name) <= 512 and re.fullmatch(r"10\.[0-9]{4,9}/\S+", name), "unknown DOI form")
    return name


def identifiers(primary, edition, journal):
    base = doi(primary)
    require(type(journal) is str)
    codes = {base, base+"v"+str(edition)}
    if journal.strip().casefold() not in ("", "na", "n/a", "none", "null"):
        codes.add(doi(journal))
    tags = {tag+fingerprint(prefix+code) for code in codes
            for tag, prefix in (("d", ""), ("r", "doi/"))}
    return fingerprint("work/"+base), sorted(tags)


def project(item, span):
    category, start, end = span
    require(item["server"].casefold() == "biorxiv" and item["category"].casefold() == category.replace("_", " "),
            "different subject or server")
    stamp = item["date"]
    require(date.fromisoformat(stamp).isoformat() == stamp and start <= stamp <= end, "outside quarter")
    version = number(item["version"])
    require(1 <= version <= 999)
    key, ids = identifiers(item["doi"], version, item["published"])
    title, abstract = item["title"], item["abstract"]
    require(isinstance(title, str) and isinstance(abstract, str))
    lengths = None
    if version == 1:
        t, a = words(clean(title)), words(clean(abstract))
        lengths = (len(t), len(a), int(not TOPIC.isdisjoint(t)), int(not SCOPE.isdisjoint(t+a)))
    return dict(work=key, ids=ids, titles=titles(title), date=stamp, version=version, first=lengths)


def parse(raw, span, cursor, expected=None):
    require(0 < len(raw) <= PAGE_LIMIT, "size exceeds limit")
    data = json.loads(raw)
    info, = data["messages"]
    records = data["collection"]
    require(info["status"] == "ok" and info["category"].casefold() == span[0].replace("_", " "), "bad response")
    require(number(info["cursor"]) == cursor)
    count = number(info["count"])
    total = number(info["total"])
    require(type(records) is list and count == len(records) and 0 < count <= 100, "incomplete page")
    require(cursor+count <= total <= 5000 and (expected is None or total == expected), "shifted frame")
    return dict(total=total, cursor=cursor, n=count, rows=[project(item, span) for item in records])


def check_directory(root):
    require(root.is_absolute() and root.resolve() == root and root.is_dir(), "indirect directory")
    require(not root.is_relative_to(REPO) and not REPO.is_relative_to(root), "use a separate directory")


def read(path, digest=None):
    require(path.is_file() and path.resolve() == path and 0 < path.stat().st_size <= 5_000_000)
    raw = path.read_bytes()
    require(digest is None or sha(raw) == digest, "different material")
    doc = json.loads(raw)
    require(encoded(doc) == raw, "noncanonical record")
    return doc
