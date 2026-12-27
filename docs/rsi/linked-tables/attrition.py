"""Post-lock loss audit. Aggregate markup only, with no change to the cohort."""
from collections import Counter
from pathlib import Path
import json
import sys
import traceback
from xml.etree import ElementTree as ET

from campaign import FILES, select, request_counts
from source import ROOT, fetch, log, need, pack, roster, sha
from links import authors


def structure(meta):
    contributors = meta.findall("contrib-group/contrib")
    typed = [x for x in contributors if x.get("contrib-type") == "author"]
    keys, _ = authors(meta)
    if keys:
        return "unexpected_key"
    if not contributors:
        return "no_direct_contributors"
    if not typed:
        return "no_explicit_author"
    patterns = [("name", "direct"), ("name-alternatives/name", "alternative"),
                ("string-name", "string"), ("name-alternatives/string-name", "alternative_string")]
    for path, label in patterns:
        if any(x.find(path+"/surname") is not None and x.find(path+"/given-names") is not None
               for x in typed):
            return label + "_both_tags"
    if any(x.find(".//surname") is not None for x in typed):
        return "surname_without_standard_pair"
    if any(x.find(".//collab") is not None for x in typed):
        return "collective"
    return "other"


def subset(trace):
    # First 16 completed in enumeration order, W0 only.
    excluded = set()
    marks = {}
    for event in trace:
        label = event.get("label", "")
        if not str(label).startswith("xml-"):
            continue
        _, i, t, rank = label.split("-")
        if int(i) >= 16 or t != "0":
            continue
        if event["event"] == "classified" and event["reason"] == "author":
            excluded.add((int(i), int(rank)))
        if event["event"] == "success":
            marks[int(i), int(rank)] = event["digest"]
    return [(i, r, marks[i, r]) for i, r in sorted(excluded)]


def main(lock, digest):
    sources = {x: sha((ROOT/x).read_bytes()) for x in FILES}
    need(sha(pack(sources)) == lock)
    events = ROOT/"events.jsonl"
    # Copy the selected positions and digests to a separate working directory before running.
    need(not events.exists())
    raw = (ROOT/"subset.json").read_bytes()
    need(sha(raw) == digest)
    cases = json.loads(raw)
    log("loss_audit", sources=sources, n=len(cases))
    pool, summary = roster("checkloss")
    need(summary["digest"] == "38186ccbcb216ddcc2b68154c9eb98b2a65a52a7ff7d698bd82e62364a5f6f48")
    sample = select(pool)
    counts = Counter()
    for k, (i, r, pin) in enumerate(cases):
        need(0 <= i < 16 and 0 <= r < 6)
        try:
            xml = fetch(sample[i][0][r]+"/fullTextXML", "xml-loss-"+str(k))
        except Exception:
            counts["unavailable"] += 1
            continue
        if sha(xml) != pin:
            counts["changed_source"] += 1
            continue
        need(b"<!ENTITY" not in xml.upper() and b"\0" not in xml)
        meta = ET.fromstring(xml).find("front/article-meta")
        counts[structure(meta)] += 1
    result = dict(expected=len(cases), structure=dict(counts),
                  **request_counts(map(json.loads, events.read_bytes().splitlines())))
    with (ROOT/"losses.json").open("xb") as f:
        f.write(pack(result))
    print(result)


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except BaseException as exc:
        frames = [q.lineno for q in traceback.extract_tb(exc.__traceback__)]
        log("audit_error", kind=type(exc).__name__, frames=frames)
        print(type(exc).__name__, frames)
        raise SystemExit(1) from None
