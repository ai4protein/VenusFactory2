"""Annual review screening. Decisions depend on identities only, never on reference counts."""
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
import json, sys

import background as bg
import identity_fetch as front
import history_checks as old
from review_index import BACKGROUND, DEVELOPMENT, PRIVATE, priority
from tally import need, digest, wire, protect, ROOT


PLAN = "51a0a5593a0633af9a43f6a4c46349d1d1a2b7472f06b5fdabd9219babb9fe14"
FIRST = ROOT / "first_pass.json"
ROSTER = PRIVATE / "first_pass.json"
SOURCES = tuple(y for y in BACKGROUND if y < 2020)


def compact(v):
    return tuple(sorted(set(i for i in v if i)))


@dataclass(frozen=True)
class Identity:
    key: int
    year: int
    titles: tuple
    dois: tuple
    abstract: str | None
    ineligible: str | None
    journal: str | None = None
    authors: tuple = ()
    linked: tuple = ()

    def signatures(self):
        for t in self.titles:
            yield "title", t
        for d in self.dois:
            yield "doi", d
        if self.abstract:
            yield "abstract", self.abstract


def background(year, r):
    cause = None if r["status"]=="covered" else r["status"]
    return Identity(r["number"], year, compact([r.get("title")]), compact([r.get("doi")]), None, cause)


def question(year, r, extra=None):
    number = int(r["number"])
    if r.get("missing"):
        return Identity(number, year, (), (), None, "no_pubmed")
    titles, dois = compact([r["title"]]), compact(r["dois"])
    cause = next((reason for fail,reason in (
        (not r["review"],"not_review"),(r["version"],"version"),
        (not titles,"no_title"),(len(dois)>1,"multiple_dois"),
        (not r["journal"],"no_journal"),(not r["authors"],"no_authors")) if fail),None)
    if extra is not None:
        need(extra["number"] == number, "primary mismatch")
        alias, cross = extra.get("title"), extra.get("doi")
        if extra["status"] != "covered":
            cause = cause or extra["status"]
        elif not (alias in titles or cross in dois) or (cross and dois and cross not in dois):
            cause = cause or "provider_conflict"
        titles, dois = compact([*titles,alias]), compact([*dois,cross])
    return Identity(number, year, titles, dois, r["abstract"], cause, r["journal"],
                    tuple(r["authors"]), tuple(map(int, r["links"])))


@dataclass
class Screen:
    previous: tuple
    seen: set = field(default_factory=set)
    links: set = field(default_factory=set)
    authors: dict = field(default_factory=dict)
    journals: dict = field(default_factory=dict)
    last: int = 0

    def reject(self, item, duplicates, linked):
        if item.ineligible:
            return item.ineligible
        if item.key in self.links or item.key in linked or item.linked:
            return "citation_link"
        _, titles, abstracts, dois, probes = self.previous
        if any(bytes.fromhex(x) in titles for x in item.titles):
            return "prior_title"
        if item.abstract and item.abstract in abstracts:
            return "prior_abstract"
        if not dois.isdisjoint(item.dois):
            return "prior_doi"
        keys = tuple(item.signatures())
        if any(token in probes for _, token in keys):
            return "probe"
        if any(duplicates[k] > 1 for k in keys):
            return "within_year"
        if not self.seen.isdisjoint(keys):
            return "earlier_year"
        return None

    def step(self, year, items, allowed=None):
        need(year > self.last and year in SOURCES + DEVELOPMENT, "chronology")
        need(all(x.year == year for x in items) and len({x.key for x in items}) == len(items),
             "annual identity")
        self.last = year
        duplicates = Counter(k for r in items for k in r.signatures())
        linked = {n for r in items for n in r.linked}
        rejected = Counter()
        selected = []
        is_question = year in DEVELOPMENT
        for x in sorted(items, key=lambda a:priority(str(a.key))):
            cause = self.reject(x, duplicates, linked)
            if allowed is not None and x.key not in allowed:
                cause = "previous_exclusion"
            if cause is None and is_question:
                need(x.authors and x.journal, "question metadata")
                if self.journals.get(x.journal,year) != year:
                    cause = "journal_seen"
                elif any(self.authors.get(a,x.journal)!=x.journal for a in x.authors):
                    cause = "author_seen"
            if cause is None:
                selected.append(x)
                if is_question:
                    self.journals[x.journal] = year
                    for a in x.authors:
                        self.authors[a] = x.journal
            else:
                rejected[cause] += 1
        self.seen.update(duplicates)
        self.links.update(linked)
        need(sum(rejected.values())+len(selected)==len(items), "paper flow")
        summary = dict(excluded=dict(rejected), retained=len(selected), inspected=len(items),
                       no_doi=sum(not r.dois for r in selected),
                       missing_abstract=sum(not r.abstract for r in selected) if is_question else None,
                       journals=len({r.journal for r in selected}) if is_question else None,
                       membership=digest(wire([r.key for r in selected])))
        return selected, summary


def make_identities(graph, questions, aliases, *, original=None):
    if original is None:
        need(not aliases, "first pass must not consult second-source records")
    else:
        roster = {i for y in DEVELOPMENT for i in original[str(y)]}
        need(set(aliases)==roster and all(type(k) is int and k>0 for k in aliases),
             "unexpected or unaccounted second-source identifiers")
        for i, r in aliases.items():
            need(str(i) in questions and type(r.get("number")) is int and r["number"]==i and
                 r["status"] in bg.REASONS, "unlinked second-source row")
            if r["status"]=="covered":
                need(type(r.get("year")) is int and r["year"]==questions[str(i)][0] and
                     r["title"], "second-source year or title")
    nodes = defaultdict(list)
    for key, (year, row) in graph.items():
        need(year in SOURCES and key == row["number"], "source year")
        nodes[year].append(background(year,row))
    for key, (year, row) in questions.items():
        need(year in DEVELOPMENT and key==row["number"], "question year")
        nodes[year].append(question(year,row,aliases.get(int(key))))
    return nodes


def disjoint(sets):
    journals, authors, used, signatures = {}, {}, set(), set()
    for y, selected in sets.items():
        for row in selected:
            need(row.key not in used and row.year==y, "duplicate node")
            need(signatures.isdisjoint(row.signatures()), "shared alias")
            used.add(row.key)
            signatures.update(row.signatures())
            if y in DEVELOPMENT:
                need(journals.setdefault(row.journal,y)==y, "journal crosses years")
                for a in row.authors:
                    need(authors.setdefault(a,row.journal)==row.journal, "author crosses journals")
    return dict(journals=len(journals), aliases=len(signatures), nodes=len(used), author_keys=len(authors))


def run(previous, nodes, original=None):
    state = Screen(previous)
    selected, summary = {}, {}
    for year in sorted(nodes):
        allowed = None if original is None else set(original[str(year)])
        selected[year], summary[str(year)] = state.step(year,nodes[year],allowed)
    return selected, dict(annual=summary, unmatched=disjoint(selected))


def historical():
    need(digest((ROOT/"MEASUREMENT.md").read_bytes()) == PLAN, "measurement")
    hist, fingerprints = old.earlier()
    frozen = json.loads(old.PUBLIC.read_bytes())
    need(digest(old.PUBLIC.read_bytes()) == front.SOURCE and fingerprints==frozen["history"], "history")
    return hist


def verify_inputs(previous):
    graph = bg.collect(False)
    questions = front.collect(False)
    need(not set(graph).intersection(map(int, questions)), "source becomes a question")
    nodes = make_identities(graph, questions, {})
    need(set(nodes)==set(SOURCES+DEVELOPMENT), "year missing")
    numbers, _, _, _, probes = previous
    for year in nodes.values():
        for row in year:
            key = str(row.key)
            need(not any(key in s for s in numbers) and digest(key.encode()) not in probes,
                 "previously exposed")
    return graph, questions, nodes


def first(previous, record=False):
    graph, questions, nodes = verify_inputs(previous)
    sets, stats = run(previous, nodes)
    roster = {str(y):[r.key for r in items] for y,items in sets.items()}
    details = dict(protocol=PLAN, history=front.SOURCE, allocation=digest(wire(roster)),
                   sources=digest(bg.PUBLIC.read_bytes()), questions=digest(front.PUBLIC.read_bytes()),
                   **stats)
    if record:
        protect(FIRST,wire(details))
        protect(ROSTER,wire(roster))
    need(FIRST.read_bytes()==wire(details) and ROSTER.read_bytes()==wire(roster), "first pass drift")
    return graph, questions, roster


if __name__ == "__main__":
    need(sys.argv[1:] in (["--record"],["--verify"]),"mode")
    _, _, planned = first(historical(),sys.argv[1]=="--record")
    print({k:len(v) for k,v in planned.items()})
