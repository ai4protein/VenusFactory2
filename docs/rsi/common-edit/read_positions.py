"""A separate reader checks the XML-to-matrix mapping, including zero-hit records.

The frozen assignment and authenticated source iterator are shared. All word
boundaries, grouping, features and matches are reconstructed here.
"""
from fractions import Fraction
import hashlib
import re
import sys
import unicodedata

from literature_http import HERE, document, home, need, pack, read, sha
import sample_articles

TRAINING = ("fit", "first", "second")
DATA = HERE / "positions.json"


def order(*items):
    return hashlib.sha256(pack(["common-edit-2026-a", *items])).hexdigest()


def wordlist(lines):
    all_words = []
    for line in lines:
        start = 0
        for j, token in enumerate(line + " "):
            if not token.isalnum():
                chunk = line[start:j]
                if any(q.isalpha() for q in chunk):
                    all_words.append(chunk)
                start = j + 1
    return all_words


def cleaned(citation):
    body = []
    for block in citation.iterfind("Article/Abstract/AbstractText"):
        value = "".join(block.itertext()).strip()
        name = block.attrib.get("Label", "").strip()
        if (value and not re.match(r"(?i)^key\s*words?\s*:", value)
                and not re.match(r"(?i)^key\s*words?\b", name)):
            body.append(value)
    return wordlist(body)


def normal(word):
    return unicodedata.normalize("NFKC", word).casefold()


def recover(number, words):
    first = {}
    for position in range(len(words) - 1, -1, -1):
        first[normal(words[position])] = position
    need(len(first) >= 80)
    return sorted(first.values(), key=lambda idx: order("positions", number, idx))[:80]


def integer(value):
    half = Fraction(1, 2)
    return int(min(1, value) * 1000 + half)


def features(words, selected):
    keys = [normal(w) for w in words]
    rows = []
    for t in selected:
        w, k = words[t], keys[t]
        size = len(w)
        capitals = len(list(filter(str.isupper, w)))
        numerals = len(list(filter(str.isdigit, w)))
        neighbours = [words[j] for j in [t - 1, t + 1] if 0 <= j < len(words)]
        special = any(any(map(str.isdigit, z)) or any(map(str.isupper, z[1:])) for z in neighbours)
        values = [Fraction(size, 16), Fraction(capitals, size),
                  size >= 2 and w[0].isupper() and sum(map(str.islower, w[1:])) == size - 1,
                  numerals != 0, Fraction(numerals, size), capitals > 0 and any(map(str.islower, w)),
                  any(map(str.isupper, w[1:])), 1 - Fraction(len(set(k)), len(k)),
                  Fraction(keys.count(k) - 1, 4), max(map(ord, w)) > 127, special, Fraction(t, len(words) - 1)]
        rows.append(list(map(integer, values)))
    return rows


def marks(citation, role, words, selected, stops):
    if role == "title":
        fields = [citation.find("./Article/ArticleTitle")]
    else:
        fields = [z for node in citation if node.tag == "KeywordList" and node.get("Owner") == "NOTNLM"
                  for z in node if z.tag == "Keyword"]
    lines = ["".join(field.itertext()) for field in fields]
    need(any(line.strip() for line in lines))
    known = {normal(w) for w in wordlist(lines) if normal(w) not in stops}
    return [int(normal(words[idx]) in known) for idx in selected]


def readback(roster, articles, label=None):
    need(label in (None, "teaching", "support", "target"))
    stops = set()
    if label:
        lines = read(HERE / "EDITS.md").decode().splitlines()
        stops = set(next(x for x in lines if x.startswith("a about above ")).split())
        need(len(stops) > 100)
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
    for number, _, xml in articles:
        code = order("article", number)
        if code not in by_code:
            continue
        need(code not in seen)
        seen.add(code)
        part, idx, side, role = by_code[code]
        citation = xml.find("./MedlineCitation")
        need(citation.findtext("./PMID").strip() == number)
        words = cleaned(citation)
        selected = recover(number, words)
        if label is None:
            raw = features(words, selected)
        else:
            raw = marks(citation, role, words, selected, stops)
        results[part].setdefault(idx, {})[side] = raw
    need(seen == set(by_code))
    return results if label is None else results[label]


def stage(key, label=None):
    front = document(DATA, key)
    lock = document(HERE / "positions.lock", front["lock"])
    sample = document(HERE / "sampling.json", lock["sample"])
    need(sample["sample"]["capacity"] is True)
    pairs = document(home() / "allocation.json", sample["private"])["roster"]
    source = document(HERE / "sampling.lock", sample["plan"])["complete"]
    fresh = readback(pairs, sample_articles.verified_articles(source), label)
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
