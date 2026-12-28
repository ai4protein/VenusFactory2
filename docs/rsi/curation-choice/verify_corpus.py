"""Independent in-memory audit of the six source collections and projections."""

from collections import Counter, defaultdict, namedtuple
from hashlib import sha256
import json
import math
import re


_SIZES = {"a_train": 2280, "a_dev": 4000, "a_test": 6000,
          "i_pos": 3536, "i_neg": 1959, "i_test": 677}
_HITS = {"a_train": 1140, "a_dev": 682, "a_test": 910, "i_test": 338}
_Doc = namedtuple("_Doc", "pid journal title abstract")


def _require(ok, subject):
    if not ok:
        raise ValueError(f"Corpus mismatch: {subject}")


def _bytes(obj):
    return json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def _tag(content, name):
    start, stop = f"<{name}>", f"</{name}>"
    body, found = content.split(start), content.count(stop)
    _require(len(body) == 2 and found == 1 and stop in body[1], "IAS field")
    return body[1].partition(stop)[0].strip()


def _parse(name, text):
    docs = {}
    if name[0] == "a":
        def rows():
            for line in text.splitlines():
                if line.strip():
                    pid, _, outlet, _, title, abstract = line.split("\t")
                    _require(outlet.strip(), "ACT journal")
                    yield _Doc(pid, outlet.strip(), title, abstract)
    else:
        def rows():
            for chunk in text.split("<ENTRY>")[1:]:
                content, closing, _ = chunk.partition("</ENTRY>")
                _require(closing, "IAS record")
                yield _Doc(_tag(content, "PMID"), "", _tag(content, "TITLE"),
                           _tag(content, "ABSTRACT"))
    for doc in rows():
        pid = doc.pid
        _require(pid.isascii() and pid.isdecimal() and len(pid) <= 9
                 and not pid.startswith("0") and pid not in docs, name + " identifier")
        docs[pid] = doc
    _require(len(docs) == _SIZES[name], name + " count")
    return docs


def _labels(name, text, docs):
    signs = ("N", "P") if name == "i_test" else ("0", "1")
    labels = {}
    for row in text.splitlines():
        if row.strip():
            pid, symbol = row.split()
            _require(pid in docs and pid not in labels and symbol in signs, name + " labels")
            labels[pid] = signs.index(symbol)
    _require(len(labels) == len(docs) and sum(labels.values()) == _HITS[name],
             name + " label counts")
    return labels


def _filter(pools):
    def identity(doc):
        def normal(value):
            return re.sub("[^a-z0-9]+", " ", value.lower()).strip()
        return doc.pid, normal(doc.title), normal(doc.abstract)

    seen, repeated = set(), set()
    for pool in pools.values():
        for doc in pool.values():
            for key in enumerate(identity(doc)):
                if key in seen:
                    repeated.add(key)
                seen.add(key)
    del seen
    kept, counts = {}, {}
    for name, pool in pools.items():
        kept[name] = []
        excluded = Counter()
        for doc in pool.values():
            values = identity(doc)
            if "" in values:
                excluded["empty"] += 1
                continue
            for j, field in enumerate(("id", "title", "abstract")):
                if (j, values[j]) in repeated:
                    excluded[field] += 1
                    break
            else:
                kept[name].append(doc)
        counts[name] = dict(total=len(pool), kept=len(kept[name]), excluded=dict(excluded))
    return kept, counts


def _tokens(doc):
    for field, content in (("T", doc.title), ("A", doc.abstract)):
        for token in set(re.split("[^a-z]+", content.lower())):
            if len(token) >= 3:
                yield field + token


def _models(kept, train):
    # First accumulate field-specific class counts in each original source.
    act = [[], []]
    for doc in kept["a_train"]:
        act[train[doc.pid]].append(doc)
    ias = [kept["i_neg"], kept["i_pos"]]

    def frequencies(rows):
        _require(rows, "empty training class")
        return Counter(word for doc in rows for word in _tokens(doc))

    def model(neg, pos):
        n0, d0 = neg
        n1, d1 = pos
        weights = {}
        for term in d0.keys() | d1.keys():
            if d0[term] + d1[term] >= 5:
                ratio = (d1[term] + 1) * (n0 + 2) / ((d0[term] + 1) * (n1 + 2))
                weights[term] = min(2, max(-2, math.log(ratio)))
        return weights

    new = [(len(rows), frequencies(rows)) for rows in act]
    old = [(len(rows), frequencies(rows)) for rows in ias]
    pooled = [(a + b, c + d) for (a, c), (b, d) in zip(new, old, strict=True)]
    return model(*pooled), model(*new), model(*old)


def _probability(model, terms):
    hits = [model[word] for word in terms if word in model]
    offset = math.fsum(hits) / math.sqrt(len(hits)) if hits else 0
    logit = math.log(1 / 3) + offset
    return math.floor(0.5 + 1000 / (1 + math.exp(min(500, max(-500, -logit)))))


def _assign(kept):
    def rank(tag, key):
        return sha256(f"{tag}|{key}".encode()).digest()

    def journal_pools(key):
        grouped = defaultdict(list)
        for doc in kept[key]:
            grouped[doc.journal].append(doc.pid)
        return grouped

    def episodes(pids, limit):
        ordered = sorted(pids, key=lambda pid: rank("paper", pid))
        return [ordered[i:i+12] for i in range(0, min(limit, len(ordered)) - 11, 12)]

    dev, test = journal_pools("a_dev"), journal_pools("a_test")
    eligible = [j for j in dev if len(dev[j]) >= 36]
    selected = sorted(eligible, key=lambda j: (-len(dev[j]), rank("break", j)))[:24]
    groups = [episodes(dev[j], 36) for j in sorted(selected, key=lambda j: rank("wave", j))]
    waves = [groups[i:i+6] for i in range(0, len(groups), 6)]
    act = [episodes(test[j], 36) for j in sorted(test.keys() - set(selected),
                                                key=lambda j: rank("wave", j))
           if len(test[j]) >= 12]
    ias = [[block] for block in episodes([d.pid for d in kept["i_test"]], _SIZES["i_test"])]
    census = dict(development=len(selected), act=len(act), ias=len(ias),
                  act_episodes=sum(len(group) for group in act), ias_episodes=len(ias),
                  capacity=len(selected) == 24 and min(len(act), len(ias)) >= 40)
    return waves, {"act": act, "ias": ias}, census


def check(sources, flow, observed, held):
    """Check projections, including a blind stage with held={}.

    Acquisition authenticates the manifest. Its bytes are not inputs here,
    so only the format of its source digest can be checked in this function.
    """
    try:
        pools = {name: _parse(name, sources[name]) for name in _SIZES}
        train = _labels("a_train", sources["la_train"], pools["a_train"])
        dev = _labels("a_dev", sources["la_dev"], pools["a_dev"])
        kept, exclusions = _filter(pools)
        _require(_bytes(exclusions) == _bytes(flow["exclusions"]), "exclusions")
        waves, tasks, census = _assign(kept)
        _require(_bytes(census) == _bytes(flow["census"]), "allocation")
        models = _models(kept, train)
        _require(list(map(len, models)) == flow["dimensions"], "vocabulary sizes")

        used = set()

        def project(name, blocks, labels=None):
            def one(pid):
                _require(pid not in used, "repeated assignment")
                used.add(pid)
                terms = sorted(_tokens(pools[name][pid]))
                scores = [_probability(model, terms) for model in models]
                if labels is not None:
                    scores.append(labels[pid])
                return scores
            return [[[one(pid) for pid in episode] for episode in group] for group in blocks]

        expected = [project("a_dev", wave, dev) for wave in waves]
        _require(_bytes(expected) == _bytes(observed), "development projections")
        blinded = {task: project(task[0] + "_test", blocks) for task, blocks in tasks.items()}
        checksums = {k: sha256(_bytes(v)).hexdigest() for k, v in blinded.items()}
        _require(checksums == flow["forecasts"], "blind forecasts")
        _require(set(flow) == {"exclusions", "census", "dimensions", "forecasts", "source"}
                 and re.fullmatch("[0-9a-f]{64}", flow["source"]), "source metadata")

        with_labels = "la_test" in sources
        _require(with_labels == ("li_test" in sources), "partial test judgments")
        _require(isinstance(held, dict) and set(held) == (set(tasks) if with_labels else set()),
                 "held endpoints")
        if with_labels:
            for task, blocks in tasks.items():
                name = task[0] + "_test"
                labels = _labels(name, sources["l" + name], pools[name])
                for group, values in zip(blocks, blinded[task], strict=True):
                    for ids, scores in zip(group, values, strict=True):
                        for pid, row in zip(ids, scores, strict=True):
                            row.append(labels[pid])
                _require(_bytes(blinded[task]) == _bytes(held[task]), task + " projections")
    except (KeyError, TypeError, IndexError, AttributeError, ArithmeticError) as exc:
        raise ValueError("Invalid corpus inputs") from exc
    return True
