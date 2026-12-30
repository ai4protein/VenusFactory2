"""Resolve journal and work aliases before pairing. Never inspect position files."""

from array import array
from collections import Counter
from dataclasses import dataclass
from itertools import chain
import re

import handoff_projection as projection
import handoff_screen as metadata
from identity import key
from transport import digest, need, pack

OLD = 1
FRAME = 2
CITING = 4


class Works:
    """Union the aliases for one work per call. Keep origin flags through late bridges."""

    def __init__(self):
        self.ids = {}
        self.parents = array("I")
        self.roles = bytearray()

    def root(self, i):
        while i != self.parents[i]:
            self.parents[i] = self.parents[self.parents[i]]
            i = self.parents[i]
        return i

    def intern(self, tag):
        need(len(tag) == 65 and tag[0] in "atdr")
        encoded = tag[0].encode("ascii") + bytes.fromhex(tag[1:])
        need(len(encoded) == 33)
        i = self.ids.get(encoded)
        if i is None:
            i = len(self.parents)
            self.ids[encoded] = i
            self.parents.append(i)
            self.roles.append(0)
        return self.root(i)

    def add(self, tags, origin=0):
        roots = set(map(self.intern, tags))
        need(roots)
        first = min(roots)
        for i in roots:
            self.parents[i] = first
            self.roles[first] |= self.roles[i]
        self.roles[first] |= origin
        return first

    def flags(self, i):
        return self.roles[self.root(i)]

    def stats(self):
        out = Counter(str(self.roles[i]) for i, p in enumerate(self.parents) if i == p)
        return dict(aliases=len(self.ids), components=sum(out.values()), flags=out)


@dataclass(frozen=True)
class Paper:
    slot: int
    authors: frozenset
    publisher: str | None
    source: int
    targets: tuple


@dataclass
class Registry:
    graph: Works
    papers: dict
    excluded: dict
    components: dict
    shadowed: set
    conflicts: Counter
    tables: dict


def add_paper(index, row, block, graph, statistics):
    need(set(block["source_tags"]) >= projection.source_tags(row))
    source = graph.add(block["source_tags"], CITING)
    authors = frozenset(block["authors"])
    need(authors and len(authors) == len(block["authors"]))
    need(all(re.fullmatch(r"[0-9a-f]{64}", v) for v in authors))
    venue = block["publisher"]
    need(venue is None or re.fullmatch(r"[0-9a-f]{64}", venue))
    targets = []
    # A single alias list is one reference. Edges never connect different
    # works merely because they occur in the same bibliography.
    for values in block["reference_tags"]:
        graph.add(values)
        statistics["references"] += 1
        statistics["missing_title_tag"] += not any(t.startswith("t") for t in values)
        statistics["missing_doi_tag"] += not any(t.startswith("d") for t in values)
    for values in block["target_tags"]:
        targets.append(graph.add(values))
    need(len(targets) == block["contexts"])
    return Paper(index, authors, venue, source, tuple(targets))


def consolidate(old, rows, schedule, serials):
    """Map scheduled articles back to full metadata before closing the serial graph."""
    track = {row["i"]: i for i, row in schedule.articles.items()}
    need(len(track) == len(schedule.articles))
    affected = {}
    for pos, row in enumerate(rows):
        i = track.get(row["i"])
        if i is None:
            continue
        need(i not in affected and not row["withheld"])
        original = schedule.articles[i]
        need(all(row[k] == original[k] for k in (*metadata.MATCH, "serials", "date", "venue")))
        affected[i] = pos
        if i in serials:
            rows[pos] = dict(row, serials=sorted(set(row["serials"]) | set(serials[i])))
    need(set(affected) == set(schedule.articles))
    merged, roles = metadata.journals(old, rows)
    labels = {}
    for j, (_, slots) in schedule.groups.items():
        names = {merged[affected[i]] for i in slots}
        need(len(names) == 1 and None not in names)
        labels[j] = names.pop()
    counts = Counter(labels.values())
    exclusions = {}
    reasons = Counter()
    for j, group in labels.items():
        prior = roles.get(group, set())
        conflicts = []
        if "pilot" in prior:
            conflicts.append("pilot")
        if "scheduled" in prior:
            conflicts.append("scheduled")
        if counts[group] > 1:
            conflicts.append("joined")
        if conflicts:
            exclusions[j] = conflicts
            reasons.update(conflicts)
    return labels, exclusions, reasons


def register(old, rows, schedule, receipts, reader=projection.identity_block):
    need(set(receipts) == set(schedule.articles))
    graph = Works()
    for entry in old.markers:
        graph.add(("r" + tag for tag in entry), OLD)
    # Both complete metadata frames include rejected and unavailable rows.
    for row in chain(old.frame, rows):
        graph.add(projection.source_tags(row), FRAME)
    papers, serials, losses = {}, {}, Counter()
    for i in sorted(receipts):
        block = reader(i, receipts[i])
        if block is None:
            losses["missing_projection"] += 1
            continue
        losses["projected"] += 1
        row = schedule.articles[i]
        additions = set(block["issn"]) - set(row["serials"])
        if additions:
            serials[i] = additions
        papers[i] = add_paper(i, row, block, graph, losses)
    labels, excluded, collisions = consolidate(old, rows, schedule, serials)
    # Count at the final roots only. A bridge that arrives late can relabel
    # both members of an apparent pair, including two prospective journals.
    multiplicity = Counter(graph.root(p.source) for p in papers.values())
    shared_frame = Counter()
    for row in chain(old.frame, rows):
        atom = graph.intern("r" + key("med/" + row["i"]))
        if atom in multiplicity:
            shared_frame[atom] += 1
    need(set(shared_frame) == set(multiplicity))
    conflict = Counter()
    shadowed = set()
    for i, paper in papers.items():
        ref = graph.root(paper.source)
        need(graph.flags(ref) & CITING and graph.flags(ref) & FRAME)
        reasons = []
        if graph.flags(ref) & OLD:
            reasons.append("historical_target")
        if multiplicity[ref] > 1:
            reasons.append("multiple_projected_sources")
        if shared_frame[ref] > 1:
            reasons.append("multiple_metadata_rows")
        if reasons:
            conflict.update(reasons)
            shadowed.add(i)
        for target in paper.targets:
            flags = graph.flags(target)
            losses["target_contexts"] += 1
            losses["context_linked_to_frame"] += bool(flags & FRAME)
            losses["context_linked_to_history"] += bool(flags & OLD)
            losses["context_linked_to_source"] += bool(flags & CITING)
    summary = dict(
        works=graph.stats(),
        origins=losses,
        conflicts=conflict,
        conflicted_sources=len(shadowed),
        journal_overlaps=collisions,
        unavailable=len(excluded),
        extra_serials=len(serials),
        membership=digest(pack(sorted(labels.items()))),
    )
    return Registry(graph, papers, excluded, labels, shadowed, conflict, summary)
