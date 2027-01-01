"""Two readers for initial covariates and an editorial change indicator.

The development entry point accepts only the six completed roles. It never
requests the XML objects of later completions, including those in the library.
"""
from __future__ import annotations

from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
import io
import os
import re
import subprocess
import sys
from xml.etree import ElementTree as ET

import editions as e
from editions import need
import allocation
import file_index as files
import paired_fields as stream
import safe_jats
import second_fields as check

TABLE = "2a013d94d5cb5cdda14642cc5846477c77ce0f48c11b5a70b889d840ab868067"
LEVELS = ("inadequate", "incomplete", "solid", "convincing", "compelling", "exceptional")


@dataclass(frozen=True, slots=True)
class Point:
    position: int
    values: tuple

    def __post_init__(self):
        need(e.integer(self.position, 0, 5))
        need(type(self.values) is tuple and len(self.values) == 8)
        need(all(e.integer(x, -1000, 1000) for x in self.values))
        v = (2*self.position - 5)*200
        need(self.values[:2] == (v, v*v//1000))
        need(self.values[2] in (-1000, -667, -333, 0, 333, 667, 1000))
        need(self.values[3] in (0, 1000) and self.values[6] in (0, 1000))
        need(self.values[7] in (-1000, 0, 1000))


class Front(stream.Fields):
    def __init__(self):
        super().__init__()
        self.roles = Counter()

    def start(self, path, attrs):
        if path == stream.REPORT:
            self.roles[attrs.get("article-type")] += 1
        super().start(path, attrs)

    def initial(self, metadata, value):
        def length(name):
            words = re.findall(r"[^\W_]+", stream.normalize(self.fields[name][0]))
            return len(words)

        def center(total, middle):
            return e.clamp(e.averaged((total-middle)*1000, middle))

        centered = (2*value-5)*200
        return Point(value, (
            centered, centered**2//1000, center(self.roles["referee-report"], 3),
            1000*int(self.roles["author-comment"] > 0), center(length("title"), 15),
            center(length("abstract"), 150), int(metadata.title_topic)*1000,
            e.clamp(1000*(metadata.first.year-2024)),
        ))


def audit(raw, version, expected):
    """Parse only first-version attributes and the relevant keyword field."""
    rank = dict(exceptional=5, compelling=4, convincing=3, solid=2, incomplete=1, inadequate=0)
    report = group = False
    terms, kinds, levels = [], [], []
    meta = ("article", "front", "article-meta")
    sub = ("article", "sub-article")
    keywords = sub + ("front-stub", "kwd-group")
    first = version == 1
    with io.BytesIO(raw) as inp:
        for event, node in ET.iterparse(inp, events=("start", "end")):
            if event == "start":
                levels.append(node.tag)
                if tuple(levels) == sub:
                    kind = node.get("article-type")
                    report = kind == "editor-report"
                    if first:
                        kinds.append(kind)
                if tuple(levels) == keywords:
                    group = report and node.get("kwd-group-type") == "evidence-strength"
                continue
            where = tuple(levels)
            retain = False
            title = meta + ("title-group", "article-title")
            abstract = meta + ("abstract",)
            if first:
                if where == title:
                    words = check.word_set(check.text(node, True))
                if where == abstract and not node.get("abstract-type"):
                    description = check.word_set(check.text(node, True))
                if where == meta + ("pub-date",) and node.get("date-type") == "original-publication":
                    year = int(node.get("iso-8601-date")[:4])
                retain = any(where[:len(w)] == w and where != w for w in (title, abstract))
            if group:
                if where == keywords + ("kwd",):
                    terms.append(rank[check.text(node).strip().lower()])
                if where == keywords:
                    group = False
                else:
                    retain = True
            if where == sub:
                report = False
            levels.pop()
            if not retain:
                node.clear()
    need(len(terms) == 1)
    v = terms[0]
    if not first:
        need(expected == v)
        return
    x = Decimal(v)*2/5-1
    features = [
        x, x*x, Decimal(kinds.count("referee-report"))/3-1,
        int("author-comment" in kinds), Decimal(len(words))/15-1,
        Decimal(len(description))/150-1, int(bool({"protein", "proteins"}.intersection(words))),
        year-2024,
    ]
    numbers = tuple(int((Decimal(max(-1, min(1, z)))*1000).quantize(1, rounding=ROUND_HALF_UP))
                    for z in features)
    need(expected.position == v and expected.values == numbers)


def summarize(raw, doc, dates):
    need(__debug__ and type(raw) is bytes and doc.version in (1, 2))
    parser = Front()
    safe_jats.parse(raw, parser)
    record = parser.result(doc)
    need(all(record.checks) and record == check.read(raw, doc))
    need(record.first == dates[0])
    level = LEVELS.index(parser.strengths[0][0])
    if doc.version == 1:
        need(record.broad)
        result = parser.initial(record, level)
    else:
        need(record.update == dates[1] and record.previous == dates[0])
        result = level
    audit(raw, doc.version, result)
    return result


def changed(point, revised):
    need(type(point) is Point and e.integer(revised, 0, 5))
    return int(point.position != revised)


@contextmanager
def archive():
    need(__debug__ and set(LEVELS) == stream.VOCABULARY)
    folder = e.private("VF2_REVIEW_XML") / "xml.git"
    need(folder.resolve() == folder and folder.is_dir())
    env = {k:v for k,v in os.environ.items() if k.upper() in {
        "SYSTEMROOT", "PATH", "TEMP", "TMP", "TMPDIR", "LANG", "WINDIR",
    }}
    env.update(GIT_ALLOW_PROTOCOL="file", GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1",
               GIT_TERMINAL_PROMPT="0", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_NO_REPLACE_OBJECTS="1", GIT_LFS_SKIP_SMUDGE="1")
    base = ["git", "--no-lazy-fetch", "-C", str(folder)]
    listing = subprocess.run(base + ["ls-tree", "-r", files.HEAD, "--", "articles", "preprints"],
                             stdin=subprocess.DEVNULL, capture_output=True, timeout=45, env=env)
    need(listing.returncode == 0 and not listing.stderr and e.sha(listing.stdout) == TABLE)
    rows = tuple(zip(files.select(listing.stdout, "first"),
                     files.select(listing.stdout, "second"), strict=True))
    need(len(rows) == 3886 and all(a.ms == b.ms and (a.version, b.version) == (1, 2) for a, b in rows))
    with subprocess.Popen(base + ["cat-file", "--batch"], env=env, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as src:
        try:
            yield src, rows
        finally:
            src.stdin.close()
            if sys.exc_info()[0]:
                src.terminate()
            rc = src.wait(timeout=60)
        need(rc == 0 and not src.stdout.read(1) and not src.stderr.read(1))


def development_keys(dates, roles):
    allocation.verify_allocation(dates, roles)
    keys = tuple(i for name in e.QUEUE for i in roles[name])
    need(len(keys) == len(set(keys)) == 280)
    need(not (set(keys) & set(roles["pending"] + roles["unavailable"] + roles["test"])))
    limit = sorted(b for _, b in dates.values())[279]
    need(set(keys) == {i for i, (_, b) in dates.items() if b <= limit})
    return keys


def development():
    dates, roles = allocation.allocation()
    permitted = development_keys(dates, roles)
    rows = []
    with archive() as (src, records):
        for i in permitted:
            x, y = (summarize(safe_jats.bytes_for(src, doc), doc, dates[i]) for doc in records[i])
            rows.append([i, x.position, list(x.values), changed(x, y)])
    return rows
