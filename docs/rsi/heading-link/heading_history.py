"""Reconcile earlier signatures. No keyword labels, article positions or model records."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from io import BytesIO
import json
import sys

import heading_projection as fields
import baseline_parts as b
from identity import key
import screen
from transport import digest, need, pack

LINKS = b.ROOT.parent / "citation-handoff"
sys.path.insert(0, str(LINKS))
import handoff_recheck as verifier  # noqa: E402
import handoff_projection as projected  # noqa: E402
import handoff_collect as collection  # noqa: E402
import handoff_years as years  # noqa: E402
import history_guard as legacy  # noqa: E402


class Journals:
    """Each alias is linked only to other names of its own venue."""

    def __init__(self):
        self.parent = {}
        self.labels = defaultdict(set)

    def root(self, k):
        links = self.parent
        if k not in links:
            links[k] = k
        while links[k] != k:
            links[k] = links[links[k]]
            k = links[k]
        return k

    def add(self, venue, roles=()):
        uid, serials, titles = venue
        names = set("s/" + s for s in serials)
        names.update("n/" + t for t in titles if t)
        if uid:
            names.add("j/" + uid)
        if not names:
            return None
        roots = {self.root(n) for n in names}
        anchor = min(roots)
        saved = self.labels[anchor]
        for other in roots - {anchor}:
            self.parent[other] = anchor
            saved.update(self.labels.pop(other, set()))
        saved.update(roles)
        return anchor

    def label(self, uid):
        name = "j/" + uid
        need(name in self.parent)
        return self.root(name)


def mark_index(rows, journals):
    names = {row["venue"] for row in rows if row["venue"]}
    for uid in names:
        need(len(uid) == 64 and len(bytes.fromhex(uid)) == 32)
        if journals is not None:
            journals.add((uid, [], []), ("earlier_scope",))
    return len(names)


def audit_index(journals=None):
    """Check the entire earlier scope trial, including ineligible identities."""
    file = fields.PUB / "scope.json"
    need(
        digest(file.read_bytes())
        == "26cf7dbfd410e6b1ab3ec98ba3a4d2c2781ed9fc85dfcc2183468d04f61861e0"
    )
    scope = json.loads(file.read_bytes())
    need(fields.scope())
    ledger = json.loads((fields.PUB / "scope_log.json").read_bytes())
    raw = (fields.SCOPE / "attempts.jsonl").read_bytes()
    need(len(ledger) == 402 and digest(raw) == scope["log"])
    need(pack(ledger) == pack(list(map(json.loads, raw.splitlines()))))
    data = []
    for n in range(200):
        start, finish = ledger[2 * n + 2 : 2 * n + 4]
        page = f"batch-{n:04d}"
        need(start["page"] == finish["page"] == page)
        need(start["stage"] == "started" and finish["stage"] == "success")
        raw = screen.read(fields.SCOPE / (page + ".json"))
        need(digest(raw) == finish["projection"])
        rows = json.loads(raw)
        need(len(rows) == 180)
        data.extend(rows)
    numbers = [row["number"] for row in data]
    need(len(set(numbers)) == len(data) == 36000)
    need(digest(pack(data)) == scope["records"] and digest(pack(numbers)) == scope["sample"])
    titles = {row["title"] for row in data if row["title"]}
    dois = {v for row in data for v in row["doi"]}
    counts = {}
    table = json.loads(screen.read(screen.REPORT))["lookup"]
    for label, ids in (("numbers", set(numbers)), ("titles", titles), ("dois", dois)):
        raw = screen.read(screen.BUNDLE / (label + ".dat"))
        need(digest(raw) == table[label]["sha256"])
        if label == "numbers":
            found = ids.intersection(line.rstrip(b"\r\n").decode("ascii") for line in BytesIO(raw))
        else:
            need(len(raw) == 32 * table[label]["n"])
            found = {bytes.fromhex(x) for x in ids}.intersection(
                raw[i : i + 32] for i in range(0, len(raw), 32)
            )
        need(len(found) == len(ids))
        counts[label] = len(found)
    need(counts == dict(numbers=36000, titles=36000, dois=34614))
    return dict(
        source=scope["records"],
        sample=scope["sample"],
        contained=counts,
        venues=mark_index(data, journals),
    )


def inventory(rows):
    """The separate unprefixed probe set can be compared in multiple namespaces."""
    result = screen.index(rows)
    entries = screen.read(screen.BUNDLE / "probes.dat")
    result["all_probes"] = {entries[i : i + 32].hex() for i in range(0, len(entries), 32)}
    return result


def namespaced(r):
    for prefix, field in (
        ("t", "t"),
        ("a", "ascii"),
        ("d", "d"),
        ("r", "canonical"),
        ("r", "doi_tag"),
    ):
        if r.get(field):
            yield prefix + r[field]
    yield "r" + key("med/" + r["i"])
    if r.get("c"):
        yield "p" + key(r["c"].lower())


def compact(alias):
    need(len(alias) == 65 and alias[0] in "artdp")
    return alias[0].encode() + bytes.fromhex(alias[1:])


def catalogue_hits(row, index):
    direct = screen.prior(row, index)
    if any(x and x in index["all_probes"] for x in (row["t"], row["ascii"], row["d"])):
        direct.append("probe_alias")
    return direct


@dataclass
class History:
    aliases: set
    authors: set
    journals: Journals
    details: dict


def all_prior():
    """Includes papers that failed selection or served only as distractors."""
    verifier.public()
    calendar_folder = b.PRIVATE / "calendar"
    pilot = b.inspect(b.AFTER, b.PILOT, calendar_folder, b.recovery())
    alias_index = set()
    for entry in pilot:
        keys = json.loads(b.path(calendar_folder, entry["part"]).read_bytes())
        need(len(set(keys)) == entry["summary"]["records"])
        alias_index.update(compact("r" + k) for k in keys)
    counts = Counter(calendar_exclusions=len(alias_index))
    old = legacy.rebuild()
    need(old.audit == verifier.pairing.load(collection.selection.SUMMARY)["history"])
    journal_table = Journals()
    for tags in old.markers:
        alias_index.update(compact("r" + x) for x in tags)
    authors = set(old.authors)
    counts["first_author_keys"] = len(authors)
    counts["first_targets"] = len(old.markers)
    counts["first_frame"] = len(old.frame)

    def add_metadata(r, roles):
        journal_table.add((None, r["serials"], [r.get("venue")]), roles)
        alias_index.update(compact(t) for t in namespaced(r))

    for r in old.frame:
        add_metadata(r, {"first_frame", *("first_" + s for s in old.roles.get(r["i"], ()))})
    del old
    schedule, manifest = collection.plan()
    need(pack(manifest) == collection.LOCK.read_bytes())
    receipt, done = collection.public(manifest)
    need(pack(receipt) == collection.OUTPUT.read_bytes())
    for r in years.check(False):
        counts["second_frame"] += 1
        add_metadata(r, ("second_frame",))
    selected = {i for row in verifier.pairing.public()["membership"] for i, _ in row["papers"]}
    for i, row in schedule.articles.items():
        counts["second_scheduled"] += 1
        item = projected.identity_block(i, done[i])
        serials = set(row["serials"])
        roles = {"second_scheduled"}
        if i in selected:
            roles.add("second_selected")
        if item is not None:
            counts["second_projections"] += 1
            authors.update(item["authors"])
            serials.update(item["issn"])
            alias_index.update(compact(t) for t in item["source_tags"])
            for tags in item["reference_tags"]:
                counts["second_bibliography_entries"] += 1
                alias_index.update(compact(t) for t in tags)
        journal_table.add((None, sorted(serials), [row["venue"]]), roles)
    counts["retained_author_keys"] = len(authors)
    counts["work_keys"] = len(alias_index)
    counts["venue_components"] = len(journal_table.labels)
    # Store the summary only. The lookup keys never leave this process.
    return History(alias_index, authors, journal_table, dict(counts))


if __name__ == "__main__":
    sys.addaudithook(verifier.pairing.protected)
    need(sys.argv[1:] == ["--earlier"])
    print(audit_index())
