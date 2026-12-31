"""Reproduce the archived journal coding, positions and values with a second reader."""
import hashlib
import sys

from archive_client import HERE, document, home, need, pack, read, sha
import fetch_metadata as source
from prior_pool import EARLIER
import text_fields as text
from read_positions import normal, wordlist, features

TRAINING = ("fit", "first", "second")
DATA = HERE / "positions.json"


def order(*items):
    return hashlib.sha256(pack(["return-history-27-a", *items])).hexdigest()


def recover(number, words):
    first = {}
    for position in range(len(words) - 1, -1, -1):
        first[normal(words[position])] = position
    need(len(first) >= 80)
    return sorted(first.values(), key=lambda idx: order("positions", number, idx))[:80]


def marks(record, role, words, selected, exclude):
    if role == "title":
        raw = [record.get("title", "")]
    else:
        raw = record.get("keywordList", {}).get("keyword", [])
        need(type(raw) is list and all(x is None or type(x) is str for x in raw))
    lines = [" ".join(text.fragments(q)) for q in raw if q]
    need(any(s.strip() for s in lines))
    terms = set(map(normal, wordlist(lines)))
    return [int(normal(words[j]) in terms and normal(words[j]) not in exclude) for j in selected]


def readback(roster, articles, label=None):
    need(label in (None, "teaching", "support", "target"))
    stops = set()
    if label:
        lines = read(EARLIER / "EDITS.md").decode().splitlines()
        stops = set(next(x for x in lines if x.startswith("a about above ")).split())
        need(len(stops) > 100)
        stops.update(("protein", "proteins"))
    groups, by_code, meta = [], {}, []
    for idx, pair in enumerate(roster):
        role, group = pair["role"], pair["group"]
        if group not in groups:
            groups.append(group)
        meta.append([role, groups.index(group), pair["omit"]])
        need(pair["order"] == order("pair", pair["support"], pair["target"]))
        for side in ["target", "support"]:
            tag = "teaching" if role in TRAINING else side
            need(pair[side] not in by_code)
            if label is None or tag == label:
                by_code[pair[side]] = tag, str(idx), side, role
    results = {"teaching": {}, "support": {}, "target": {}, "groups": meta}
    seen = set()
    for number, _, article in articles:
        code = order("article", number)
        if code not in by_code:
            continue
        need(code not in seen)
        seen.add(code)
        part, idx, side, role = by_code[code]
        need(article["id"] == number == article["pmid"])
        words = wordlist(text.fragments(article["abstractText"], abstract=True))
        selected = recover(number, words)
        if label is None:
            raw = features(words, selected)
        else:
            raw = marks(article, role, words, selected, stops)
        results[part].setdefault(idx, {})[side] = raw
    need(seen == set(by_code))
    return results if label is None else results[label]


def stage(key, label=None):
    front = document(DATA, key)
    lock = document(HERE / "positions.lock", front["lock"])
    sample = document(HERE / "sampling.json", lock["sample"])
    need(sample["sample"]["capacity"] is True)
    pairs = document(home() / "allocation.json", sample["private"])["roster"]
    origin = document(HERE / "sampling_keywords.lock", sample["plan"])["complete"]
    fresh = readback(pairs, source.verified(origin), label)
    if label is not None:
        return fresh
    need(front["pairs"] == len(fresh["groups"]) and set(fresh) == set(front["data"]))
    for name, panel in fresh.items():
        expected = read(home() / ("vectors_" + name + ".json"), front["data"][name])
        need(pack(panel) == expected)
    print("exact feature replay", len(pairs), "pairs", 160 * len(pairs), "positions", sha(pack(fresh)))


if __name__ == "__main__":
    need(len(sys.argv) == 2)
    stage(sys.argv[1])
