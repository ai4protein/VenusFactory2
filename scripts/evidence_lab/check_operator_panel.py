"""Audit a frozen bibliographic panel independently of the production ranking path.

Shared steps are source preparation, training and the eight per-title features.
Everything from ordering the cohort through reciprocal-rank fusion and top-ten
credit is checked here. No documents or individual identifiers are returned.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from scripts.evidence_lab.operator_panel import _prepare, _fit, _scores

ROOT = Path(__file__).resolve().parents[2]
DIR = "docs/rsi/feedback-operator/"
NEEDED = {DIR + name for name in ("slots.json", "decisions.json", "inventory.json",
                                   "PROTOCOL.md", "locked.json")}
NEEDED.update("scripts/evidence_lab/operator_" + name + ".py" for name in ("titles", "episodes", "panel"))
N_TRAIN = 30_000
SALT = "vf-operator-split-v1|"
TOPICS = ("expression", "family & domains", "function", "interaction", "names",
          "pathology & biotech", "ptm/processing", "sequences", "structure", "subcellular location")
METHODS = ("coverage", "idf_coverage", "word_lift", "tf_lift",
           "tfidf_centroid", "bm25_lift", "bigram_lift", "trigram_lift",
           "rrf_coverage", "rrf_lift", "rrf_centroid_bm25", "rrf_ngrams",
           "rrf_words", "rrf_multiscale", "rrf_coverage_ngrams", "rrf_all")
COMBINATIONS = ("12", "34", "56", "78", "123456", "4678", "278", "12345678")
TIES = ("any", "first", "top_ten", "cutoff", "all")


def _check(ok, reason):
    if not ok:
        raise ValueError(reason)


def _digest(value):
    data = json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    return sha256(data.encode("utf8")).hexdigest()


def _unique(pairs):
    obj = dict(pairs)
    _check(len(obj) == len(pairs), "Duplicate frozen key")
    return obj


def _read(name):
    root = ROOT.resolve(strict=True)
    path = root
    for part in name.split("/"):
        _check(part and part == part.rstrip(". ") and not re.search(r"[:\\\x00]", part),
               "Invalid frozen path")
        path = path / part
        _check(not path.is_symlink() and path.resolve().is_relative_to(root), "Indirect frozen path")
    _check(path.is_file(), "Missing frozen file")
    return path.read_bytes()


def _freeze():
    receipt = _read(DIR + "frozen.json")
    table = json.loads(receipt, object_pairs_hook=_unique)
    _check(type(table) is dict and NEEDED.issubset(table), "Incomplete freeze")
    for name, digest in table.items():
        content = _read(name)
        _check(sha256(content).hexdigest() == digest, "Frozen file changed")
        if name == DIR + "inventory.json":
            inventory = json.loads(content, object_pairs_hook=_unique)
    return sha256(receipt).hexdigest(), _digest(inventory)


def _partition(meta, training, evaluation, titles, labels):
    counts = Counter(titles.values())
    unique = [p for p in titles if counts[titles[p]] == 1]
    _check(titles.keys() <= labels.keys(), "Unlinked record")
    eligible = [p for p in unique if labels[p]]
    _check(all(set(labels[p]) <= set(TOPICS) for p in eligible), "Unknown topic")
    ordered = sorted(eligible, key=lambda p: sha256((SALT+p).encode("ascii")).hexdigest())
    groups, unused = divmod(len(ordered)-N_TRAIN, 300)
    _check(groups > 0 and training == ordered[:N_TRAIN]
           and evaluation == ordered[N_TRAIN:N_TRAIN+300*groups], "Incorrect split or hash order")
    expected = dict(vocabulary=list(TOPICS), methods=list(METHODS), order_prefix=SALT,
                    title_count=len(titles), residual_aliases=len(titles)-len(unique),
                    no_specific_topic=len(unique)-len(eligible), eligible=len(ordered),
                    training=N_TRAIN, groups=groups, group_size=300, pools_per_group=3,
                    pool_size=100, evaluated=len(evaluation), remainder=unused,
                    train_sha256=_digest(training), assignment_sha256=_digest(ordered),
                    titles_sha256=_digest(titles),
                    subjects_sha256=_digest({p: sorted(labels[p]) for p in titles}))
    _check(_digest({key: meta.get(key) for key in expected}) == _digest(expected),
           "Cohort fields disagree")
    return groups


def _rank(values, counter):
    # Descending (score, -position) implements the protocol tie order explicitly.
    ranked = sorted(((value, -i) for i, value in enumerate(values)), reverse=True)
    vals = [v for v, _ in ranked]
    counter["any"] += len(set(vals)) < 100
    counter["first"] += vals[0] == vals[1]
    counter["top_ten"] += len(set(vals[:10])) < 10
    counter["cutoff"] += vals[9] == vals[10]
    counter["all"] += vals[0] == vals[-1]
    return [-negative for _, negative in ranked]


def _orders(vectors, counts):
    """100 vectors of eight scores for a single query, no information on labels."""
    orders = []
    for column, values in enumerate(zip(*vectors)):
        orders.append(_rank(values, counts[column]))
    # Each paper gets its own vector of rank contributions for the eight methods.
    contributions = [[0] * 9 for _ in range(100)]
    for method, ordered in enumerate(orders, 1):
        for i, doc in enumerate(ordered):
            contributions[doc][method] = 1_000_000_000 // (61+i)
    for spec in COMBINATIONS:
        indices = tuple(map(int, spec))
        values = (sum(doc[j] for j in indices) for doc in contributions)
        orders.append(_rank(values, counts[len(orders)]))
    return [order[:10] for order in orders]


def _review(model, ids, titles, labels, counts):
    vectors = [_scores(model, titles[p]) for p in ids]
    _check(len(vectors) == 100 and all(len(v) == 10 and all(len(w) == 8 for w in v) for v in vectors),
           "Invalid feature dimensions")
    heads = [_orders(query, counts) for query in zip(*vectors)]
    recorded = [{i for i, p in enumerate(ids) if topic in labels[p]} for topic in TOPICS]
    return [[len(members.intersection(top)) * 1000 for top in orders]
            for members, orders in zip(recorded, heads)]


def verify(folder, panel):
    """Check a panel dictionary against the frozen inputs under the local output folder.

    Denominators count all group × pool × topic queries, including empty-credit
    queries. The cutoff rate counts equality of raw scores at ranks ten and eleven.
    """
    frozen = _freeze()
    _check(type(panel) is dict and _digest(panel.get("meta")) == frozen[1], "Wrong panel inventory")
    meta, training, held, titles, labels = _prepare(Path(folder))
    _check(_digest(meta) == frozen[1] and _freeze() == frozen, "Wrong source inventory")
    groups = _partition(meta, training, held, titles, labels)
    rows = panel.get("rows")
    _check(type(rows) is list and len(rows) == groups, "Wrong number of groups")
    model = _fit((titles[p], labels[p]) for p in training)
    counts = [Counter() for _ in METHODS]
    for group, row in enumerate(rows, 1):
        start = 300*(group-1)
        pools = [_review(model, held[j:j+100], titles, labels, counts)
                 for j in range(start, start+300, 100)]
        expected = dict(topic=group, reviews=[list(triple) for triple in zip(*pools)])
        _check(_digest(row) == _digest(expected), f"Panel mismatch in group {group}")
    _check(_freeze() == frozen, "Freeze changed during audit")
    queries = 30*groups
    ties = {method: {name: dict(count=c[name], fraction=c[name]/queries) for name in TIES}
            for method, c in zip(METHODS, counts)}
    return dict(groups=groups, pool_queries=queries, checked_cells=16*queries, ties=ties,
                freeze_sha256=frozen[0], inventory_sha256=frozen[1], rows_sha256=_digest(rows))
