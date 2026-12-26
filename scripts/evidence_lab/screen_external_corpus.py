"""Prepare aggregate CLEF content judgments for the locked screening study.

Run from the checkout with:
    python scripts/evidence_lab/screen_external_corpus.py ../screening-validation/clef-external

Only the seven named inputs, a pre-existing seal and the external protocol are
read. The script never opens model calls, study rankings or evaluation results.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STUDY = ROOT / "docs/rsi/screening-study"
PROTOCOL_SHA = "effa19236b2f9a4baf8e224a822a535ec1bb48a5dcf471e605abdcbf16dd6aa6"
INPUTS = {
    2017: ("qrel_content_test.txt", "Test_Data_Sheffield-run-1", "Test_Data_Sheffield-run-2"),
    2018: ("full.test.content.2018.qrels", "sheffield-general_terms.task2", "sheffield-query_terms.task2"),
}
EXCLUSIONS = "synergy_excluded_pmid.txt"
MIN_POOL = 100
MIN_POSITIVE = 4


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def commitment(study):
    """Fail closed before inspecting external inputs or deriving any outcomes."""
    lock = study / "locked.json"
    protocol = study / "external/PROTOCOL.md"
    for path in (lock, protocol):
        require(path.is_file() and not path.is_symlink(), f"Requires pre-existing {path.name}")
    raw = lock.read_bytes()
    seal = json.loads(raw)
    expected = {f"g1-c{i}-shared" for i in range(1, 7)}
    expected.update(f"g{g}-c{i}-{a}" for g in range(2, 5) for i in range(1, 7)
                    for a in ("feedback", "masked", "fixed"))
    require(set(seal["calls"]) == expected and all(
        re.fullmatch("[0-9a-f]{64}", d) for d in [seal["dispatch"], *seal["calls"].values()]
    ), "Missing or malformed trial digests")
    protocol_digest = digest(protocol.read_text(encoding="utf8").encode())
    require(protocol_digest == PROTOCOL_SHA, "External protocol changed")
    return {"lock_sha256": digest(raw), "protocol_sha256_lf": protocol_digest}


def number(value):
    if not re.fullmatch("[0-9]+", value) or int(value) <= 0:
        raise ValueError("Malformed positive integer")
    return int(value)


def read_input(path, kind, audit):
    """Normalize numeric PMIDs. Return labels or the earliest rank for each distinct pair."""
    raw = path.read_bytes()
    info = dict(sha256=digest(raw), bytes=len(raw), lines=0, blank=0, repeats=0, leading_zero=0)
    audit[path.name] = info
    values = defaultdict(dict)
    excluded = set()
    for line_no, line in enumerate(raw.decode("utf-8-sig").splitlines(), 1):
        info["lines"] += 1
        tokens = line.split()
        if not tokens:
            info["blank"] += 1
            continue
        loc = f"{path.name} line {line_no}"
        try:
            if kind == "exclude":
                require(len(tokens) == 1, "Expected one PMID")
                pmid = number(tokens[0])
                info["leading_zero"] += int(tokens[0].startswith("0"))
                info["repeats"] += int(pmid in excluded)
                excluded.add(pmid)
                continue
            require(kind in ("labels", "rank"), "Unknown source type")
            require(len(tokens) == (4 if kind == "labels" else 6), "Invalid column count")
            topic, flag, raw_id, value = tokens[:4]
            require(re.fullmatch("CD[0-9]{6}", topic), "Unexpected review identifier")
            pmid = number(raw_id)
            info["leading_zero"] += int(raw_id.startswith("0"))
            if kind == "labels":
                require(flag == "0" and value in ("0", "1"), "Expected binary content judgment")
                score = int(value)
            else:
                expected = "NF" if path.name.startswith("Test_Data") else "0"
                require(flag == expected and tokens[5] == path.name.removesuffix(".task2"), "Unexpected run tag")
                require(math.isfinite(float(tokens[4])), "Non-finite retrieval score")
                score = number(value)
            found = values[topic]
            if pmid in found:
                info["repeats"] += 1
                if kind == "labels":
                    require(score == found[pmid], "Conflicting judgments")
                else:
                    score = min(found[pmid], score)
            found[pmid] = score
        except (ValueError, OverflowError) as exc:
            raise ValueError(f"Invalid {kind} input at {loc}") from exc
    if kind == "exclude":
        require(excluded, "Empty exclusion list")
        info["distinct_ids"] = len(excluded)
        return excluded
    require(values, "Empty topic file")
    info.update(topics=len(values), distinct_pairs=sum(len(v) for v in values.values()))
    return dict(values)


def components(pools):
    """Build connected components on the complete unfiltered topic pools across both years."""
    neighbors = {topic: set() for topic in pools}
    links = []
    for a, b in itertools.combinations(sorted(pools), 2):
        n = len(pools[a].keys() & pools[b].keys())
        if 5 * n >= min(len(pools[a]), len(pools[b])):
            neighbors[a].add(b)
            neighbors[b].add(a)
            links.append(dict(left=a, right=b, overlap=n))
    family = {}
    for root in sorted(pools):
        pending = [root]
        while pending:
            topic = pending.pop()
            if topic not in family:
                family[topic] = root
                pending.extend(neighbors[topic] - family.keys())
    return family, links


def rank_stats(values, labels):
    ranks = set(values.values())
    return {
        "unjudged": len(values.keys() - labels.keys()),
        "unranked_before_exclusion": len(labels.keys() - values.keys()),
        "tied_positions": len(values) - len(ranks),
        "nonconsecutive": sorted(ranks) != list(range(1, len(ranks) + 1)),
    }


def summarize(years, labels, rankings, excluded):
    family, links = components(labels)
    frequency = Counter(pmid for pool in labels.values() for pmid in pool)
    shared = {pmid for pmid, count in frequency.items() if count > 1}
    rows, flow = [], []
    for topic in sorted(labels, key=lambda t: (years[t], t)):
        contents = labels[topic]
        unfiltered = set(contents)
        previously_seen = unfiltered & excluded
        repeated = unfiltered & shared
        remaining = unfiltered - previously_seen - repeated
        n = len(remaining)
        positives = sum(contents[w] for w in remaining)
        identity = dict(year=years[topic], topic=topic, family=family[topic])
        reasons = []
        if n < MIN_POOL:
            reasons.append("under_100")
        if positives < MIN_POSITIVE:
            reasons.append("under_four_inclusions")
        detail = dict(identity, unfiltered=len(contents), prior_only=len(previously_seen - repeated),
                      shared_only=len(repeated - previously_seen), both=len(previously_seen & repeated),
                      removed=len(unfiltered - remaining), remaining=n, positives=positives, exclusions=reasons)
        flow.append(detail)
        budget = n // 5
        hits = {}
        for role in ("parent", "proposal"):
            values = rankings[topic, role]
            detail[role] = rank_stats(values, contents)
            missing = remaining - values.keys()
            detail[role]["missing_after_exclusion"] = len(missing)
            if reasons:
                continue
            require(not missing, f"{topic} {role} lacks {len(missing)} retained identifiers")
            order = sorted(remaining, key=lambda w: (values[w], w))
            hits[role] = sum(contents[w] for w in order[:budget])
        if not reasons:
            rows.append(dict(identity, n=n, budget=budget, positives=positives, **hits))
    return dict(rows=rows, flow=flow, links=links, shared_distinct_pmids=len(shared))


def collect(raw, study=STUDY):
    seal = commitment(study)
    files, labels, years, rankings = {}, {}, {}, {}
    excluded = read_input(raw / EXCLUSIONS, "exclude", files)
    mapping = {}
    for year, (qrel, parent, proposal) in INPUTS.items():
        mapping[str(year)] = dict(labels=qrel, parent=parent, proposal=proposal)
        topics = read_input(raw / qrel, "labels", files)
        require(not labels.keys() & topics.keys(), "Repeated topic identifier across years")
        labels.update(topics)
        years.update(dict.fromkeys(topics, year))
        for role, name in (("parent", parent), ("proposal", proposal)):
            ranks = read_input(raw / name, "rank", files)
            require(ranks.keys() == topics.keys(), f"Different set of topics in {name}")
            rankings.update({(topic, role): pool for topic, pool in ranks.items()})
    summary = summarize(years, labels, rankings, excluded)
    summary.update(seal, inputs=files, mapping=mapping, exclusion_file=EXCLUSIONS, conventions={
        "identity": "PMIDs compared as positive decimal integers, with any leading zeros removed.",
        "families": "Minimum topic key of each component before exclusions, using both years together.",
        "links": "At least one fifth of the smaller unfiltered topic, including links within a year.",
        "duplicates": "Collapse identical judgments and use the lowest submitted rank of each work.",
        "exclusion": "Remove the union of prior IDs and every ID in multiple topics. Reasons can overlap.",
        "selection": "After exclusions, order each run by ascending rank then numeric PMID. No seed.",
        "counts": "parent and proposal are positive judgments within floor(n / 5).",
    })
    require(commitment(study) == seal, "Study commitment changed during processing")
    target = study / "external/cohorts.json"
    data = (json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    if target.exists():
        require(not target.is_symlink() and target.read_bytes().replace(b"\r\n", b"\n") == data,
                "Existing external cohort differs. Original retained.")
    else:
        with target.open("xb") as f:
            f.write(data)
    return summary


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("raw", type=Path)
    args = cli.parse_args()
    result = collect(args.raw)
    for year in INPUTS:
        rows = [r for r in result["rows"] if r["year"] == year]
        print(year, len(rows), "eligible topics in", len({r["family"] for r in rows}), "families")
