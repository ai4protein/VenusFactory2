"""Offline UPCLASS bibliographic topic inventory and explicitly sealed evaluation.

No model calls or network access. Only the training partition supplies feature
statistics. A missing topic has no recorded credit, not a human negative judgment.
"""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from math import log
from pathlib import Path, PurePosixPath
import re
import tarfile
from typing import NamedTuple

from scripts.evidence_lab.attribution_corpus import _normal

ROOT = Path(__file__).resolve().parents[2]
STUDY = "docs/rsi/feedback-operator"
REQUIRED = {f"{STUDY}/{n}" for n in (
    "slots.json", "decisions.json", "inventory.json", "PROTOCOL.md", "locked.json"
)} | {f"scripts/evidence_lab/operator_{n}.py" for n in ("panel", "episodes", "titles")}
ARCHIVE = "upclass_labels.tar.gz"
ARCHIVE_SHA256 = "f78b174f6d99b8dae68cca9b20089efc2f605733beeb08d420b1472463b49e0e"
TOPICS = (
    "expression", "family & domains", "function", "interaction", "names",
    "pathology & biotech", "ptm/processing", "sequences", "structure", "subcellular location",
)
TOPIC_SET = frozenset(TOPICS)
TRAIN = 30_000
POOL = 100
GROUP = POOL * 3
KEY = "vf-operator-split-v1|"
SCALE = 1_000_000
METHODS = (
    "coverage", "idf_coverage", "word_lift", "tf_lift",
    "tfidf_centroid", "bm25_lift", "bigram_lift", "trigram_lift",
    "rrf_coverage", "rrf_lift", "rrf_centroid_bm25", "rrf_ngrams",
    "rrf_words", "rrf_multiscale", "rrf_coverage_ngrams", "rrf_all",
)
# Zero-based indexes into the eight base rankings. All weights are one.
FUSIONS = (
    (0, 1), (2, 3), (4, 5), (6, 7),
    (0, 1, 2, 3, 4, 5), (3, 5, 6, 7), (1, 6, 7), tuple(range(8)),
)


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _digest(value):
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(raw.encode("utf8")).hexdigest()


def _unique(pairs):
    obj = dict(pairs)
    _require(len(pairs) == len(obj), "Duplicate JSON field")
    return obj


def _source_file(name):
    _require(type(name) is str and name and "\\" not in name and ":" not in name
             and all(p and p not in (".", "..") and p == p.rstrip(" .") for p in name.split("/")),
             "Expected canonical repository path")
    base = ROOT.resolve(strict=True)
    path = base
    for piece in name.split("/"):
        path /= piece
        _require(not path.is_symlink(), "Indirect frozen path")
    _require(path.is_file() and path.resolve(strict=True).is_relative_to(base),
             "Missing or external frozen file")
    return path.read_bytes()


def _seal():
    raw = _source_file(STUDY + "/frozen.json")
    files = json.loads(raw, object_pairs_hook=_unique)
    _require(type(files) is dict and REQUIRED <= files.keys(), "Incomplete assessment freeze")
    for name, expected in files.items():
        _require(type(expected) is str and re.fullmatch("[0-9a-f]{64}", expected),
                 "Invalid assessment digest")
        data = _source_file(name)
        _require(sha256(data).hexdigest() == expected, "Frozen bytes changed")
        if name == STUDY + "/inventory.json":
            inventory = json.loads(data, object_pairs_hook=_unique)
    return sha256(raw).hexdigest(), _digest(inventory)


def _subjects(lines):
    """Use only columns two and six. Union all rows before removing the marker."""
    subjects = {}
    count = 0
    for line in lines:
        fields = line.rstrip(b"\r\n").split(b"\t")
        _require(len(fields) == 6, "Invalid labels table")
        pmid = fields[1].decode("ascii")
        _require(re.fullmatch("[1-9][0-9]*", pmid), "Invalid bibliographic identifier")
        tags = {tag.decode("ascii").lower() for tag in fields[5].split(b"||")}
        tags.discard("unclassified")
        _require(tags <= TOPIC_SET, "Unexpected curation topic")
        subjects.setdefault(pmid, set()).update(tags)
        count += 1
    return subjects, count


def _labels(folder):
    path = folder / "upclass-feasibility-validation" / ARCHIVE
    _require(path.is_file() and not path.is_symlink(), "Missing labels archive")
    raw = path.read_bytes()
    _require(sha256(raw).hexdigest() == ARCHIVE_SHA256, "Changed labels archive")
    with tarfile.open(fileobj=BytesIO(raw), mode="r|gz") as stream:
        reader = None
        for member in stream:
            key = PurePosixPath(member.name)
            _require(not key.is_absolute() and ".." not in key.parts and "\\" not in member.name
                     and ":" not in member.name, "Unexpected archive path")
            if member.isdir():
                continue
            _require(reader is None and member.isfile() and not member.sparse
                     and key.suffix == ".tsv" and member.size == 82_345_349,
                     "Unexpected archive member")
            reader = stream.extractfile(member)
            _require(reader is not None, "Missing labels table")
            with reader:
                result, rows = _subjects(reader)
        _require(reader is not None and rows == 483_159 and len(result) == 201_358,
                 "Incomplete labels inventory")
    return result


def _titles(folder):
    from scripts.evidence_lab import operator_titles
    return operator_titles.records(folder / "upclass-titles-validation")


def _key(pid):
    return sha256((KEY + pid).encode("ascii")).digest()


def _prepare(folder):
    titles, source = _titles(folder)
    labels = _labels(folder)
    _require(all(type(p) is str and re.fullmatch("[1-9][0-9]*", p)
                 and type(t) is str and t and _normal(t) == t for p, t in titles.items()),
             "Invalid normalized title inventory")
    _require(titles.keys() <= labels.keys(), "Unlinked title")
    # The source removes aliases before presentation. Never let topic eligibility
    # turn a repeated document into an apparently unique one.
    frequency = Counter(titles.values())
    usable = [p for p, t in titles.items() if frequency[t] == 1]
    ids = sorted((p for p in usable if labels[p]), key=_key)
    _require(len(ids) >= TRAIN + GROUP, "Insufficient distinct publications")
    groups, remainder = divmod(len(ids) - TRAIN, GROUP)
    meta = dict(
        source=source, labels_sha256=ARCHIVE_SHA256, vocabulary=list(TOPICS),
        methods=list(METHODS), order_prefix=KEY, title_count=len(titles),
        residual_aliases=len(titles)-len(usable), no_specific_topic=len(usable)-len(ids),
        eligible=len(ids), training=TRAIN, groups=groups, group_size=GROUP,
        pools_per_group=3, pool_size=POOL, evaluated=groups*GROUP, remainder=remainder,
        train_sha256=_digest(ids[:TRAIN]), assignment_sha256=_digest(ids),
        titles_sha256=_digest(titles),
        subjects_sha256=_digest({p: sorted(labels[p]) for p in titles}),
    )
    return meta, ids[:TRAIN], ids[TRAIN:TRAIN+groups*GROUP], titles, labels


class _Index(NamedTuple):
    n: int
    tokens: int
    words: dict
    bigrams: dict
    trigrams: dict


def _terms(title, kind):
    if kind == "char":
        return {title[j:j+3] for j in range(len(title)-2)}
    words = title.split()
    if kind == "pair":
        return set(zip(words, words[1:]))
    return set(words)


def _features(rows, totals, kind):
    # [document frequency, document frequencies for each of the ten topics].
    df = {}
    for title, members in rows:
        for term in _terms(title, kind):
            row = df.get(term)
            if row is None:
                row = df[term] = [0] * (1 + len(TOPICS))
            row[0] += 1
            for j in members:
                row[j+1] += 1
    n = len(rows)
    features = {}
    for term, counts in df.items():
        freq = counts[0]
        if freq < 2:
            continue
        # Class-conditional document frequency smoothed toward corpus frequency
        # by four pseudo-documents. The corpus includes the class itself.
        lift = tuple(round(SCALE * log((n * hits + 4 * freq) / (freq * (total + 4))))
                     for hits, total in zip(counts[1:], totals))
        if kind == "word":
            idf = round(SCALE * log((n + 1) / (freq + 1)))
            features[term] = idf, tuple(counts[1:]), lift
        else:
            features[term] = lift
    return features


def _fit(training):
    """training is an iterable of (normalized title, set of specific topics)."""
    totals = [0] * len(TOPICS)
    rows, length = [], 0
    for title, tags in training:
        _require(title and tags and tags <= TOPIC_SET, "Invalid training document")
        members = tuple(i for i, tag in enumerate(TOPICS) if tag in tags)
        for j in members:
            totals[j] += 1
        length += len(title.split())
        rows.append((title, members))
    _require(length > 0, "Empty training set")
    return _Index(len(rows), length, *(_features(rows, totals, k) for k in ("word", "pair", "char")))


def _scores(model, title):
    """Ten vectors, each of eight integer scores. The input has no test labels."""
    scores = [[0]*8 for _ in TOPICS]
    frequency = Counter(title.split())
    size = sum(frequency.values())
    norm = 0
    for word, f in frequency.items():
        if word not in model.words:
            continue
        idf, hits, weights = model.words[word]
        norm += (f * idf)**2
        tfidf = f * idf**2
        numerator = 22 * f * model.tokens
        denominator = (10*f + 3) * model.tokens + 9*model.n*size
        for row, h, w in zip(scores, hits, weights):
            if w > 0 and h >= 2:
                row[0] += 1
                row[1] += idf
            row[2] += w
            row[3] += f * w
            row[4] += tfidf * h
            if w > 0:
                row[5] += numerator * w // denominator
    for row in scores:
        row[3] //= max(1, size)
        row[4] = row[4]**2 // max(1, norm)
    for col, kind, table in ((6, "pair", model.bigrams), (7, "char", model.trigrams)):
        support = 0
        for term in _terms(title, kind):
            weights = table.get(term)
            if weights is not None:
                support += 1
                for row, w in zip(scores, weights):
                    row[col] += w
        for row in scores:
            row[col] //= max(1, support)
    return scores


def _top_ten(model, pool):
    """Per-topic rankings with the preassigned document order breaking all ties."""
    _require(len(pool) == POOL, "Incomplete pool")
    by_doc = [_scores(model, title) for title in pool]
    top = []
    for k in range(len(TOPICS)):
        points = [[0] * POOL for _ in range(8)]
        heads = []
        for j, weights in enumerate(points):
            order = sorted(range(POOL), key=lambda i: -by_doc[i][k][j])
            heads.append(order[:10])
            for r, i in enumerate(order, 1):
                weights[i] = 10**9 // (60 + r)
        for fusion in FUSIONS:
            combined = [sum(points[j][i] for j in fusion) for i in range(POOL)]
            heads.append(sorted(range(POOL), key=lambda i: -combined[i])[:10])
        top.append(heads)
    return top


def _panel(training, held, titles, labels):
    model = _fit((titles[p], labels[p]) for p in training)
    rows = []
    for start in range(0, len(held), GROUP):
        reviews = [[] for _ in TOPICS]
        for offset in range(start, start+GROUP, POOL):
            ids = held[offset:offset+POOL]
            # The document order, scores and fused rankings precede the lookup.
            heads = _top_ten(model, [titles[p] for p in ids])
            for topic, review, orders in zip(TOPICS, reviews, heads):
                review.append([1000*sum(topic in labels[ids[i]] for i in order) for order in orders])
        rows.append(dict(topic=len(rows)+1, reviews=reviews))
    return rows


def build(folder: Path, score: bool = False) -> dict:
    """Inventory by default. An explicit True also requires the frozen source receipt."""
    if type(score) is not bool:
        raise TypeError("score must be a boolean")
    if score:
        frozen = _seal()
    meta, training, held, titles, labels = _prepare(folder)
    if not score:
        return meta
    _require(frozen[1] == _digest(meta) and _seal() == frozen, "Frozen inventory mismatch")
    rows = _panel(training, held, titles, labels)
    _require(_seal() == frozen, "Assessment freeze changed during scoring")
    return dict(meta=meta, rows=rows)
