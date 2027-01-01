"""Publication-level eligibility for eLife preprint pairs. No grade or article text in the result."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
import re
import unicodedata

import safe_jats

META = ("article", "front", "article-meta")
REPORT = ("article", "sub-article")
GROUP = REPORT + ("front-stub", "kwd-group")
ORIGINAL = "original-publication"
STRENGTH = "evidence-strength"
VOCABULARY = {"inadequate", "incomplete", "solid", "convincing", "compelling", "exceptional"}
PROTEIN = re.compile(r"(?<![^\W_])proteins?(?![^\W_])")
CC = re.compile(r"https?://creativecommons\.org/(?:licenses/by/[0-9]+\.[0-9]+|publicdomain/zero/1\.0)/?")
BLOCK = {"p", "sec", "break", "br", "li", "list-item", "title", "label", "caption"}
TESTS = ("article", "identity", "license", "text", "date", "editor", "strength")


def normalize(s):
    return unicodedata.normalize("NFKC", s).casefold()


def topic(text):
    return bool(PROTEIN.search(normalize(text)))


def tags(title, dois):
    """Title and DOI projections used by reference-linkage/reading.py."""
    keys = set()
    name = " ".join(re.findall(r"[^\W_]+", normalize(title)))
    asc = " ".join(re.findall(r"[a-z0-9]+", title.lower()))
    def add(prefix, text):
        keys.add(prefix + sha256(text.encode("utf-8")).hexdigest())
    if name:
        add("t", name)
        add("r", "title/" + name)
    if asc:
        add("a", asc)
    for doi in dois:
        add("d", doi)
        add("r", "doi/" + doi)
    return frozenset(keys)


def status(editors, strengths):
    if not editors:
        return "no_editor"
    if editors != 1:
        return "many_editors"
    if not strengths or strengths == [[]]:
        return "absent"
    if len(strengths) != 1:
        return "many_groups"
    if len(strengths[0]) != 1:
        return "many_terms"
    return "unique" if strengths[0][0] in VOCABULARY else "outside_vocabulary"


def as_date(values):
    if len(values) != 1:
        return None
    try:
        d = date.fromisoformat(values[0])
    except (ValueError, TypeError):
        return None
    return d if d.isoformat() == values[0] else None


@dataclass(frozen=True)
class Projection:
    checks: tuple
    category: str
    title_topic: bool
    abstract_topic: bool
    indexed_title: frozenset
    indexed_doi: frozenset
    first: object
    update: object
    previous: object

    @property
    def broad(self):
        return self.title_topic or self.abstract_topic

    def failures(self):
        return {name for name, ok in zip(TESTS, self.checks) if not ok}


class Fields:
    """Collect only selected front-matter fields and controlled keyword cardinality."""
    def __init__(self):
        self.work = False
        self.fields = defaultdict(list)
        self.dates = defaultdict(list)
        self.licenses = []
        self.reports = 0
        self.report = self.group = False
        self.strengths = []
        self.location = None
        self.key = None
        self.parts = []

    def collect(self, path, key):
        assert self.location is None
        self.location = path
        self.key = key
        self.parts = []

    def start(self, path, a):
        if self.location is not None:
            if path[-1] in BLOCK:
                self.parts.append(" ")
            return
        if path == ("article",):
            self.work = a.get("article-type") == "research-article"
        elif path[:3] == META:
            tail = path[3:]
            if tail == ("title-group", "article-title"):
                self.collect(path, "title")
            elif tail == ("abstract",) and not a.get("abstract-type"):
                self.collect(path, "abstract")
            elif tail == ("article-id",):
                kind = a.get("pub-id-type")
                if kind == "publisher-id":
                    self.collect(path, "publisher")
                elif kind == "doi":
                    self.collect(path, "version" if a.get("specific-use") == "version" else "doi")
            elif tail == ("pub-date",):
                self.dates[a.get("date-type")].append(a.get("iso-8601-date"))
            elif tail == ("pub-history", "event", "date") and a.get("date-type") == "reviewed-preprint":
                self.dates["previous"].append(a.get("iso-8601-date"))
            elif tail == ("permissions", "license"):
                self.licenses.append(a.get("xlink:href", ""))
        elif path == REPORT:
            self.report = a.get("article-type") == "editor-report"
            self.reports += int(self.report)
        elif path == GROUP:
            self.group = self.report and a.get("kwd-group-type") == STRENGTH
            if self.group:
                self.strengths.append([])
        elif self.group and path == GROUP + ("kwd",):
            self.collect(path, "strength")

    def content(self, text):
        if self.location is not None:
            self.parts.append(text)

    def end(self, path):
        if path == self.location:
            value = "".join(self.parts).strip()
            if self.key == "strength":
                self.strengths[-1].append(value.lower())
            else:
                self.fields[self.key].append(value)
            self.location = self.key = None
            self.parts = []
        elif self.location is not None and path[-1] in BLOCK:
            self.parts.append(" ")
        if path == REPORT:
            self.report = False
        if path == GROUP:
            self.group = False

    def result(self, doc):
        assert doc.version in (1, 2)
        items = self.fields
        doi = f"10.7554/elife.{doc.ms}"
        version = doi + f".{doc.version}"
        known = (items["publisher"] == [str(doc.ms)]
                 and [s.lower() for s in items["doi"]] == [doi]
                 and [s.lower() for s in items["version"]] == [version])
        titles, abstracts = items["title"], items["abstract"]
        title = titles[0] if len(titles) == 1 else ""
        abstract = abstracts[0] if len(abstracts) == 1 else ""
        stamp = as_date(self.dates[ORIGINAL])
        update = as_date(self.dates["update"])
        previous = as_date(self.dates["previous"])
        dates_ok = (stamp is not None and
                    (not self.dates["update"] if doc.version == 1 else
                     update is not None and previous == stamp and stamp < update))
        rating = status(self.reports, self.strengths)
        licensed = len(self.licenses) == 1 and CC.fullmatch(self.licenses[0]) is not None
        checks = (self.work, known, licensed, bool(title and abstract), dates_ok,
                  self.reports == 1, rating == "unique")
        assert len(checks) == len(TESTS)
        return Projection(checks, rating, any(map(topic, titles)), any(map(topic, abstracts)),
                          tags(title, []), tags("", (doi, version) if known else ()),
                          stamp, update, previous)


def read(raw, doc):
    fields = Fields()
    safe_jats.parse(raw, fields)
    return fields.result(doc)


def dates_agree(a, b):
    return (a.first is not None and a.first == b.first == b.previous and
            b.update is not None and b.update > a.first)


def by_version(records):
    return {
        "n": len(records), "title": sum(s.title_topic for s in records),
        "broad": sum(s.broad for s in records), "usable": sum(all(s.checks) for s in records),
        "strength": dict(Counter(s.category for s in records)),
        "failures": {k:sum(k in s.failures() for s in records) for k in TESTS},
    }


def paired(first, second, subset):
    unpaired = set(subset) - second.keys()
    ids = sorted(set(subset) & second.keys())
    failures = {}
    for i in ids:
        left, right = first[i], second[i]
        reasons = left.failures() | right.failures()
        if not dates_agree(left, right):
            reasons.add("date")
        failures[i] = reasons
    tried = set()
    counts = []
    for key in TESTS:
        new = {i for i in ids if key in failures[i]}
        previous = len(tried)
        tried.update(new)
        counts.append(dict(test=key,any=len(new),lost=len(tried)-previous,left=len(ids)-len(tried)))
    selected = set(ids) - tried
    assert len(selected) + len(tried) + len(unpaired) == len(subset)
    return dict(initial=len(subset),both=len(ids),missing=len(unpaired),checks=counts,
                first=by_version([first[i] for i in ids]),second=by_version([second[i] for i in ids]),
                eligible=len(selected)), selected
