"""Aggregate CLEF TAR 2019 content judgments for three Sheffield expansions.

Library only. The caller controls when a locked analysis may read the inputs.
No files are written. Results contain topic counts and provenance, never article IDs.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from hashlib import sha256
from itertools import combinations
from math import isfinite
from pathlib import Path
import re

OLD = {2017: "qrel_content_test.txt", 2018: "full.test.content.2018.qrels"}
DOMAINS = ("DTA", "Intervention", "Prognosis", "Qualitative")
QRELS = {domain: f"full.test.{domain.lower()}.content.2019.qrels" for domain in DOMAINS}
EXCLUDED = "synergy_excluded_pmid.txt"
COLUMNS = ("parent", "Chi-Squared", "Log_Likelihood", "Odds_Ratio")
RUNS = {
    "DTA": dict(zip(COLUMNS, ("DTA_sheffield-baseline", "DTA_sheffield-Chi-Squared",
                              "DTA_sheffield-Log_Likelihood", "DTA_sheffield-Odds_Ratio"), strict=True)),
    "Intervention": dict(zip(COLUMNS, ("Intervention_sheffield-baseline", "Intervention_sheffield-Chi_Squared",
                                       "Intervention_sheffield-Log_likelihood", "Intervention_sheffield-Odds_Ratio"),
                             strict=True)),
}
Node = tuple[int, str, str]


def _lines(path, width, sources):
    raw = path.read_bytes()
    info = {"sha256": sha256(raw).hexdigest(), "bytes": len(raw), "records": 0, "blank": 0,
            "leading_zero_pmids": 0}
    sources[path.name] = info
    for number, line in enumerate(raw.decode("utf-8-sig").splitlines(), 1):
        fields = line.split()
        if not fields:
            info["blank"] += 1
            continue
        location = f"{path.name} line {number}"
        if len(fields) != width:
            raise ValueError(f"Unexpected column count at {location}")
        if width != 1 and not re.fullmatch(r"[A-Za-z0-9_.-]+", fields[0]):
            raise ValueError(f"Unexpected topic at {location}")
        token = fields[0 if width == 1 else 2]
        if not re.fullmatch("[0-9]+", token) or int(token) <= 0:
            raise ValueError(f"Invalid PMID at {location}")
        info["records"] += 1
        info["leading_zero_pmids"] += int(token.startswith("0"))
        yield fields, int(token), location
    if not info["records"]:
        raise ValueError(f"Empty input {path.name}")


def _judgments(path, sources):
    labels = defaultdict(dict)
    repeats = 0
    for fields, work, location in _lines(path, 4, sources):
        if fields[3] not in ("0", "1"):
            raise ValueError(f"Nonbinary content judgment at {location}")
        label = int(fields[3])
        group = labels[fields[0]]
        if work in group:
            if group[work] != label:
                raise ValueError(f"Conflicting content judgments at {location}")
            repeats += 1
        group[work] = label
    sources[path.name].update(topics=len(labels), repeated_identical_judgments=repeats)
    return dict(labels)


def _ranking(path, expected, sources):
    """Check each complete unfiltered pool. No imputation of gaps or duplicate ranks."""
    order = defaultdict(dict)
    observed = defaultdict(set)
    for fields, work, location in _lines(path, 6, sources):
        topic = fields[0]
        if topic not in expected or work not in expected[topic]:
            raise ValueError(f"Unjudged topic or candidate at {location}")
        if not re.fullmatch("[0-9]+", fields[3]):
            raise ValueError(f"Invalid rank at {location}")
        try:
            valid = isfinite(float(fields[4]))
        except ValueError:
            valid = False
        if not valid:
            raise ValueError(f"Invalid score at {location}")
        rank = int(fields[3])
        if work in order[topic]:
            raise ValueError(f"Duplicate ranked PMID at {location}")
        if rank in observed[topic]:
            raise ValueError(f"Duplicate rank at {location}")
        order[topic][work] = rank
        observed[topic].add(rank)

    zero_based = 0
    for topic, labels in expected.items():
        if order[topic].keys() != labels.keys():
            missing = len(labels.keys() - order[topic].keys())
            raise ValueError(f"{path.name} {topic} missing {missing} ranked candidates")
        ranks = observed[topic]
        first = min(ranks)
        if first not in (0, 1) or max(ranks) - first + 1 != len(labels):
            raise ValueError(f"Nonconsecutive ranks in {path.name} {topic}")
        zero_based += int(first == 0)
    sources[path.name].update(topics=len(order), missing=0, duplicate_pmids=0, duplicate_ranks=0,
                              zero_based_topics=zero_based)
    return dict(order)


def _components(pools):
    """Include old pools, both non-target domains and ineligible topics as possible bridges."""
    links = []
    graph = {node: set() for node in pools}
    for left, right in combinations(sorted(pools), 2):
        a, b = pools[left], pools[right]
        common = len(a.keys() & b.keys())
        if left[2] == right[2] or 5 * common >= min(len(a), len(b)):
            graph[left].add(right)
            graph[right].add(left)
            links.append({"left": list(left), "right": list(right), "shared": common,
                          "same_topic": left[2] == right[2], "smaller": min(len(a), len(b))})
    connected = {}
    for root in sorted(pools):
        if root in connected:
            continue
        members = set()
        frontier = [root]
        while frontier:
            node = frontier.pop()
            if node not in members:
                members.add(node)
                frontier.extend(graph[node] - members)
        family = min((n[2] for n in members if n[0] == 2019), default=None)
        contaminated = any(n[0] < 2019 for n in members)
        for node in members:
            connected[node] = (family, contaminated)
    return connected, links


def corpus(old: Path, new: Path) -> dict:
    """Read the declared content judgments and eight runs, returning anonymous aggregates."""
    old, new = Path(old), Path(new)
    sources, pools = {}, {}
    for year, file in OLD.items():
        for topic, labels in _judgments(old / file, sources).items():
            pools[year, "test", topic] = labels
    for domain, file in QRELS.items():
        for topic, labels in _judgments(old / file, sources).items():
            pools[2019, domain, topic] = labels

    groups, links = _components(pools)
    prior = {w for node, labels in pools.items() if node[0] < 2019 for w in labels}
    excluded = {work for _, work, _ in _lines(old / EXCLUDED, 1, sources)}
    sources[EXCLUDED]["duplicates"] = sources[EXCLUDED]["records"] - len(excluded)
    # Count before removing entire connected components and out-of-scope domains.
    counts = Counter(w for node, pool in pools.items() if node[0] == 2019 for w in pool)
    repeated = {w for w, n in counts.items() if n > 1}

    rows, flow = [], []
    removed = Counter()
    reasons = Counter()
    for domain in DOMAINS:
        topics = {node[2]: labels for node, labels in pools.items() if node[:2] == (2019, domain)}
        ranking = {column: _ranking(new / file, topics, sources) for column, file in RUNS.get(domain, {}).items()}
        for topic in sorted(topics):
            family, linked = groups[2019, domain, topic]
            original = topics[topic]
            keys = set(original)
            # Mutually exclusive attrition counts use this fixed priority.
            drops = {"old_component": len(keys) if linked else 0}
            if linked:
                keys.clear()
            for name, avoid in (("old_pmid", prior), ("synergy", excluded), ("shared_2019", repeated)):
                drops[name] = len(keys & avoid)
                keys.difference_update(avoid)
            n = len(keys)
            positives = sum(original[k] for k in keys)
            exclusions = []
            if linked:
                exclusions.append("old_component")
            if domain not in RUNS:
                exclusions.append("out_of_scope_domain")
            if not linked:
                if n < 100:
                    exclusions.append("under_100")
                if positives < 4:
                    exclusions.append("under_four_inclusions")
            identity = dict(family=family, topic=topic, domain=domain)
            flow.append(dict(identity, unfiltered=len(original), removed=drops, remaining=n,
                             positives=positives, exclusions=exclusions))
            removed.update(drops)
            reasons.update(exclusions)
            if exclusions:
                removed["ineligible_topic"] += n
                continue
            budget = n // 5
            hits = {}
            for column in COLUMNS:
                order = ranking[column][topic]
                chosen = sorted(keys, key=order.__getitem__)[:budget]
                hits[column] = sum(original[k] for k in chosen)
            rows.append(dict(identity, n=n, budget=budget, positives=positives, **hits))
    if sum(removed.values()) + sum(row["n"] for row in rows) != sum(counts.values()):
        raise ValueError("Unreconciled attrition across 2019 topics")
    return {
        "rows": rows, "inputs": sources, "runs": RUNS, "flow": flow, "links": links,
        "excluded_topics_by_reason": dict(reasons), "removed_pairs": dict(removed),
        "unfiltered_2019_pairs": sum(counts.values()), "multiple_topic_pmids": len(repeated),
        "conventions": {
            "family": "Minimum 2019 topic in the full connected component before any filtering.",
            "link": "Same topic ID or shared PMIDs covering at least 20% of the smaller original pool.",
            "pmid": "Positive decimal integer, ignoring leading zeros. Collapse identical judgments.",
            "attrition": "Disjoint pair counts in order old component, old PMID, SYNERGY, multiple 2019 pools, "
                         "ineligible topic. Topic exclusion reasons can overlap.",
            "ranks": "All target-domain pools must match each run exactly before filtering with unique consecutive "
                     "ranks from 0 or 1. Reorder retained candidates by submitted rank and read floor(n/5).",
        },
    }
