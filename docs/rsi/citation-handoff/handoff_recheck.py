"""A second, protected reconstruction of selected identities. No opening of positions."""

from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
import re
import subprocess
import sys

import handoff_assignment as pairing
import handoff_aliases as aliases
import handoff_collect as articles
from handoff_population import ROOT
import handoff_years as calendar
import history_guard as history
from identity import key
import screen
from transport import digest, need, pack, write

OUTPUT = ROOT / "identity_review.json"
CODE = ("handoff_recheck.py", "test_handoff_recheck.py", "RECHECK.md")


def witnesses():
    return dict(
        code={f: digest((ROOT / f).read_bytes()) for f in CODE},
        original=pairing.seal(),
        roster=digest(pairing.OUTPUT.read_bytes()),
        legacy={p.name: digest(p.read_bytes()) for p in (screen.REPORT, screen.RECENT)},
    )


def selected(schedule, prior, catalog, report):
    """Use the final private component keys instead of public schedule numbers."""
    seen = set(prior)
    selected_works, journals = {}, set()
    dates = Counter()
    for choice in report["membership"]:
        j = choice["group"]
        label = catalog.components[j]
        need(j not in catalog.excluded and label and label not in journals)
        journals.add(label)
        left, right = choice["papers"]
        a, b = [date.fromisoformat(schedule.articles[i]["date"]) for i, _ in (left, right)]
        dates["ordered" if a < b else "tied_or_inverted"] += 1
        for i, indices in (left, right):
            item = catalog.papers[i]
            need(i not in catalog.shadowed and item.authors.isdisjoint(seen))
            seen.update(item.authors)
            for role, work in [
                ("source", item.source),
                *(("target", item.targets[t]) for t in indices),
            ]:
                entity = catalog.graph.root(work)
                need(entity not in selected_works)
                flags = catalog.graph.flags(entity)
                need(flags == (aliases.FRAME | aliases.CITING if role == "source" else 0))
                selected_works[entity] = role
    checks = report["retained"]
    c = Counter(selected_works.values())
    need(len(journals) == checks["distinct_journals"] == sum(report["counts"]))
    need(c["source"] == checks["sources"] and c["target"] == checks["targets"])
    need(len(seen) - len(prior) == checks["authors"])
    groups = report["groups"]
    rotations = pairing.pairs.donors(groups, catalog.components) if groups else []
    need(report["assignment"] == digest(pack(rotations)))
    need(len(rotations) == report["donor_count"])
    return selected_works, dates


def selected_tags(graph, members):
    """An alias from an unselected projection can still identify a selected component."""
    lookup = defaultdict(dict)
    for name, i in graph.ids.items():
        j = graph.root(i)
        if j in members:
            lookup[chr(name[0])][name[1:]] = j
    return lookup


def match_works(tags, members, history_matches, files):
    counts = defaultdict(set)
    for field, code, pool in (
        ("titles", "t", files["titles"]),
        ("dois", "d", files["dois"]),
        ("numbers", "r", files["numbers"]),
        ("extra_dois", "d", (bytes.fromhex(s) for s in history_matches["extra_dois"])),
        ("extra_ascii", "a", (bytes.fromhex(s) for s in history_matches["extra_ascii"])),
    ):
        table = tags[code]
        for name in pool:
            j = table.get(name)
            if j is not None:
                counts[members[j], field].add(j)
    out = {}
    for category in ("source", "target"):
        hits, parts = set(), {}
        for (role, field), found in counts.items():
            if role == category:
                parts[field] = len(found)
                hits.update(found)
        out[category] = dict(components=len(hits), fields=parts)
    return out


def keys(label):
    raw = screen.read(screen.BUNDLE / (label + ".dat"))
    recorded = pairing.load(screen.REPORT)["lookup"][label]
    need(len(raw) == recorded["size"] and digest(raw) == recorded["sha256"])
    if label == "numbers":
        n = 0
        for i in raw.splitlines():
            n += 1
            if screen.identifier_class(i.decode("ascii")) == "med":
                yield bytes.fromhex(key("med/" + i.decode("ascii")))
        need(n == recorded["n"])
        return
    need(len(raw) == 32 * recorded["n"])
    for start in range(0, len(raw), 32):
        yield raw[start : start + 32]


def check_sources(schedule, catalog, works):
    rows = list(schedule.articles.values())
    restricted = screen.index(rows)
    matched = Counter(field for row in rows for field in screen.prior(row, restricted))
    files = {k: keys(k) for k in ("titles", "dois", "numbers")}
    flags = match_works(selected_tags(catalog.graph, works), works, restricted, files)
    return dict(scheduled=len(rows), direct=matched, aliases=flags)


def permitted(report, dates, check):
    need(sum(dates.values()) == sum(report["counts"]))
    return (
        report["ready"] is True
        and not dates.get("tied_or_inverted")
        and not check["direct"]
        and check["aliases"]["source"]["components"] == 0
    )


def rebuild():
    pin = witnesses()
    report = pairing.public()
    receipts = articles.run(verify_private=True)
    schedule, plan = articles.plan()
    need(pack(plan) == articles.LOCK.read_bytes())
    old = history.rebuild()
    need(old.audit == pairing.load(articles.selection.SUMMARY)["history"])
    catalog = aliases.register(old, calendar.check(False), schedule, receipts)
    private = pairing.pairs.choose(schedule, catalog, old.authors)
    private.update(protocol=pin["original"], articles=digest(articles.OUTPUT.read_bytes()))
    need(pack(report) == pack(private))
    works, dates = selected(schedule, old.authors, catalog, report)
    checks = check_sources(schedule, catalog, works)
    need(pin == witnesses())
    return dict(
        binding=pin,
        reconstructed=digest(pack(private)),
        counts=report["counts"],
        dates=dates,
        checks=checks,
        advance=permitted(report, dates, checks),
    )


def public(require=False):
    report = pairing.public()
    data = pairing.load(OUTPUT)
    pin = witnesses()
    need(pin == data["binding"] and data["reconstructed"] == pin["roster"])
    need(data["counts"] == report["counts"])
    known = data["dates"]
    need(set(known) <= {"ordered", "tied_or_inverted"})
    need(all(type(n) is int and n >= 0 for n in known.values()))
    checks = data["checks"]
    need(checks["scheduled"] == articles.layout(pairing.load(articles.LOCK)))
    for k in ("source", "target"):
        s = checks["aliases"][k]
        need(type(s["components"]) is int and 0 <= s["components"] <= report["retained"][k + "s"])
        need(all(type(n) is int and 0 < n <= s["components"] for n in s["fields"].values()))
        need(s["components"] <= sum(s["fields"].values()))
    need(data["advance"] is permitted(report, known, checks))
    if require:
        need(data["advance"] is True)
    return data


def guarded():
    """Run only the pinned offline checker. Do not inherit its hook in the writer process."""
    expected = digest(pack(public(True)))
    path = Path(__file__).resolve()
    need(path == ROOT / CODE[0] and re.fullmatch(r"[a-f0-9]{64}", expected))
    outcome = subprocess.run(
        [sys.executable, "-B", "-E", "-S", "-W", "error", str(path), "--check"],
        cwd=ROOT,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    need(not outcome.stderr and outcome.stdout.decode("ascii").splitlines()[-1] == expected)
    need(digest(pack(public(True))) == expected)
    return expected


if __name__ == "__main__":
    sys.addaudithook(pairing.protected)
    args = sys.argv[1:]
    if args == ["--public"]:
        value = public()
    elif args in (["--build"], ["--check"]):
        if args == ["--build"]:
            need(not OUTPUT.exists() and not OUTPUT.is_symlink())
        value = rebuild()
        if args == ["--build"]:
            write(OUTPUT, value)
        need(pack(value) == pack(public()))
    else:
        raise SystemExit("Use --build, --check or --public")
    print(value["counts"], value["dates"], value["checks"], value["advance"])
    print(digest(pack(value)))
