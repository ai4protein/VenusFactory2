"""Project archived text annotations onto an already frozen list of word positions.

Only training data have a release entry point here. No term, character offset,
article identifier, ordered feature row or label vector goes into a public lock.
"""
from collections import Counter, defaultdict
import json
import re
import sys

import additional_links as d
import expanded_inputs as a
import index_inputs as i
import pairing as p
import word_shape as w

FEATURES = "9071a846ac3311428c79c5f0a676484c9875cfd90dd6f2a1b159f4e611897a89"
CODES = ("protein", "protein_familiy_or_group", "protein_complex", "protein_variant", "protein_enum")
TAGS = {prefix + "-" + name for prefix in ("B", "I") for name in CODES}
PROTEIN = re.compile(r"(?<![\w#])G#protein(?:_[A-Za-z0-9_]+)?(?=$|[\s),;])")
TEACHING = i.HERE / "teaching_labels.lock"
FILES = ("word_shape.py", "pairing.py", "expanded_inputs.py", "additional_links.py",
         "index_inputs.py", "annotation.py", "test_annotation.py", "ANNOTATION.md")


def xml_sentence(node):
    """Compute half-open intervals while reconstructing all nested text and tails."""
    parts, intervals = [], []
    cursor = 0

    def append(text):
        nonlocal cursor
        if text:
            parts.append(text)
            cursor += len(text)

    def visit(item):
        start = cursor
        append(item.text)
        for child in item:
            visit(child)
            append(child.tail)
        if item.tag == "cons" and PROTEIN.search(item.get("sem", "")):
            i.need(cursor > start, "empty annotated span")
            intervals.append((start, cursor))

    i.need(node.tag == "sentence")
    visit(node)
    sentence = "".join(parts)
    i.need(sentence == "".join(node.itertext()))
    # Independently propagate labels down the XML tree and compare the mask.
    stack = []

    def mark(item, active):
        active = active or (item.tag == "cons" and bool(PROTEIN.search(item.get("sem", ""))))
        stack.extend([active] * len(item.text or ""))
        for child in item:
            mark(child, active)
            stack.extend([active] * len(child.tail or ""))

    mark(node, False)
    i.need(len(stack) == len(sentence) and
           {j for j, flag in enumerate(stack) if flag} == {j for x, y in intervals for j in range(x, y)})
    return sentence, intervals


def from_genia(wanted):
    if not wanted:
        return
    for index, node in enumerate(a.genia()):
        if index not in wanted:
            continue
        row = wanted[index]
        i.need(node.findtext("articleinfo/bibliomisc") == row["origin"])
        yield row, [xml_sentence(s) for s in node.findall("abstract/sentence")]


def profields(rows, tokens, first):
    """The source convention includes the spelling 'familiy'."""
    i.need(len(first) > 0 and tokens[:len(first)] == first and len(tokens) == len(rows))
    i.need(all(len(r) == 2 and r[0] == t and (r[1] == "O" or r[1] in TAGS)
               for t, r in zip(tokens, rows, strict=True)), "unexpected source tag")
    return [(word, [] if tag == "O" else [(0, len(word))]) for word, tag in rows[len(first):]]


def from_progene(wanted):
    if not wanted:
        return
    with a.corpus() as archive:
        for index, (number, name, uri) in enumerate(a.progene_files(archive)):
            if index not in wanted:
                continue
            row = wanted[index]
            group, tokens, first = a.text_check(archive, name, uri)
            i.need(row["origin"] == group and row["numbers"] == [number])
            lines = archive.read(name).decode("utf-8").splitlines()
            fields = [line.split() for line in lines if line.strip()]
            yield row, profields(fields, tokens, first)


def gene_intervals(title, body, records):
    text = title + " " + body
    offset = len(title) + 1
    result = []
    seen = set()
    for key, kind, x, y, exact in records:
        if kind not in ("GENE", "GENE-Y", "GENE-N"):
            continue
        i.need(key not in seen and x.isdecimal() and y.isdecimal())
        seen.add(key)
        start, end = int(x), int(y)
        i.need(0 <= start < end <= len(text) and text[start:end] == exact, "annotation offset mismatch")
        if end <= len(title):
            continue
        i.need(start >= offset and body[start-offset:end-offset] == exact, "annotation crosses title")
        result.append((start - offset, end - offset))
    return result


def from_drugprot(wanted):
    if not wanted:
        return
    docs = {}
    for index, (part, number, title, body) in enumerate(d.paragraphs()):
        if index not in wanted:
            continue
        row = wanted[index]
        i.need(row["origin"] == part and row["numbers"] == [number] and (part, number) not in docs)
        docs[part, number] = row, title, body
    selected = defaultdict(list)
    with d.official() as source:
        for part in sorted({k for k, _ in docs}):
            for line in source.read(d.path(part, "entities")).decode("utf-8").splitlines():
                # Do not interpret any annotation outside this release.
                key = part, line.partition("\t")[0]
                if key not in docs:
                    continue
                fields = line.split("\t")
                i.need(len(fields) == 6)
                selected[key].append(fields[1:])
    for key, (row, title, body) in docs.items():
        yield row, [(body, gene_intervals(title, body, selected[key]))]


def annotated(selected):
    remaining = Counter(r["group"] for r in selected)
    for name, reader in (("Genia", from_genia), ("ProGene", from_progene), (d.NAME, from_drugprot)):
        wanted = {r["index"]: r for r in selected if r["group"] == name}
        i.need(len(wanted) == remaining.pop(name, 0))
        fetched = set()
        for row, records in reader(wanted):
            i.need(row["index"] not in fetched and row == wanted[row["index"]])
            fetched.add(row["index"])
            yield row, records
        i.need(fetched == wanted.keys(), "missing article")
    i.need(not remaining)


def labels(records, words, sampled):
    """Check the interval test against an independent character mask."""
    marked = []
    for text, intervals in records:
        mask = bytearray(len(text))
        for lo, hi in intervals:
            i.need(0 <= lo < hi <= len(text))
            mask[lo:hi] = bytes([1]) * (hi - lo)
        marked.append(mask)
    flags = []
    for position in sampled:
        line, start, end, surface = words[position]
        raw, intervals = records[line]
        i.need(raw[start:end] == surface)
        hit = any(x < end and y > start for x, y in intervals)
        i.need(hit == any(marked[line][start:end]))
        flags.append(int(hit))
    return flags


def numeric(space, seal):
    i.need(space in w.SPACES)
    batch, people = w.roster()
    route = w.routes(batch["pairs"])[space]
    rows = [people[k] for k in route]
    original = {p.identity(r): lines for r, lines in w.bodies(rows)}
    features = json.loads(i.read(w.private(space), seal["panels"][space]))
    i.need(original.keys() == route.keys())
    counts, result = Counter(), {}
    for row, records in annotated(rows):
        key = p.identity(row)
        n, side = route[key]
        index = str(n)
        lines = [text for text, _ in records]
        i.need(lines == original.pop(key), "body reconstruction")
        words = p.occurrences(lines)
        chosen = batch["samples"][key]
        i.need(chosen == p.positions(key, words) and len(chosen) == p.WIDTH)
        i.need(w.project(words, chosen) == features[index][side], "positions changed")
        entry = result.setdefault(index, {})
        i.need(side not in entry)
        entry[side] = labels(records, words, chosen)
        counts[row["group"]] += 1
    i.need(not original and sum(counts.values()) == len(route))
    i.need({(k, side) for k in result for side in result[k]} ==
           {(k, side) for k in features for side in features[k]})
    return result, dict(counts)


def run(args):
    create = args == ["--record-teaching"]
    i.need(create or (len(args) == 2 and args[0] == "--check-teaching"))
    private = i.home() / "teaching_labels.json"
    if create:
        i.need(not TEACHING.exists() and not private.exists())
    else:
        i.read(TEACHING, args[1])
    features = json.loads(i.read(w.SEAL, FEATURES))
    i.need(all(i.sha(i.read(i.HERE / k)) == h for k, h in features["inputs"].items()))
    code = {name: i.sha(i.read(i.HERE / name)) for name in FILES}
    values, counts = numeric("teaching", features)
    i.need(counts == {"ProGene": 42, "DrugProt": 108} and len(values) == 75)
    i.need(all(set(t) == {"target", "support"} for t in values.values()))
    payload = i.pack(values)
    commitment = i.pack(dict(features=FEATURES, files=code, counts=counts, positions=sum(counts.values()) * p.WIDTH,
                             labels=i.sha(payload)))
    i.store(private, payload, create)
    i.store(TEACHING, commitment, create)
    print("aligned teaching documents", counts, "positions", sum(counts.values()) * p.WIDTH,
          "commitment", i.sha(commitment))


if __name__ == "__main__":
    run(sys.argv[1:])
