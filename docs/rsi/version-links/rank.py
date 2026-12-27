"""Sparse retrieval over anonymous token sequences. No text or remote services.

Index one fixed corpus per evaluation partition. The corpus (including empty
documents) determines document frequencies and mean length. Eligibility filters
every result, but never refits those statistics. Pseudonyms must already have
been randomly assigned independently of linkage. Only exactly equal computed
scores use ascending pseudonym order. All methods abstain on zero scores,
without padding the list.

The word and ordered adjacent-pair vectors use raw counts times smoothed IDF,
1 + ln((N+1)/(df+1)). Unseen query features have df=0 and enter the query norm.
BM25 uses positive IDF and counts repeated query tokens repeatedly. A unique
exact match gets one vote of 1.0, ambiguous and empty matches get no vote.

Edit similarity reranks only the union of the first WINDOW positive results
of each of the first four methods. Fusion gives each of the first five methods
one vote of 1/(RRF_OFFSET + rank) per result through WINDOW, counting from 1.
The output limit k never changes either window, even for k > WINDOW.
"""

from collections import Counter, defaultdict
from heapq import nsmallest
from math import fsum, hypot, log, log1p


METHODS = ("exact", "bm25", "tfidf", "bigram", "edit", "rrf")
WINDOW = 30
RRF_OFFSET = 60
K1 = 1.2
B = 0.75


def _validate(tokens):
    if not isinstance(tokens, tuple) or not all(isinstance(t, str) and t for t in tokens):
        raise ValueError("Expected a tuple of nonempty anonymous token strings")


def _pairs(tokens):
    return zip(tokens, tokens[1:])


def _rank(scores, limit):
    return nsmallest(limit, scores.items(), key=lambda item: (-item[1], item[0]))


def _normalized(counts, idf, unseen):
    weights = {t: count * idf.get(t, unseen) for t, count in counts.items()}
    norm = hypot(*sorted(weights.values()))
    return {t: weight / norm for t, weight in weights.items()}


def _total(terms):
    # Numerical order is independent of both token aliases and insertion order.
    # Preserve even one-ulp score differences after the reduction.
    return terms[0] if len(terms) == 1 else fsum(sorted(terms))


class _Postings:
    """Store one entry per observed document-feature combination."""

    def __init__(self, docs, *, pairs=False):
        n = len(docs)
        self.pairs = pairs
        self.unseen = 1 + log(n + 1)
        self.lists = {}
        df = Counter()
        for tokens in docs.values():
            df.update(set(_pairs(tokens) if pairs else tokens))
        self.idf = {t: 1 + log((n + 1) / (freq + 1)) for t, freq in df.items()}
        avg = sum(map(len, docs.values())) / n if n else 0
        for name, tokens in docs.items():
            if not tokens:
                continue
            counts = Counter(_pairs(tokens) if pairs else tokens)
            penalty = K1 * (1 - B + B * len(tokens) / avg)
            for t, weight in _normalized(counts, self.idf, self.unseen).items():
                postings = self.lists.setdefault(t, [])
                if pairs:
                    postings.append((name, weight))
                else:
                    rarity = log1p((n - df[t] + 0.5) / (df[t] + 0.5))
                    bm = rarity * (K1 + 1) * counts[t] / (counts[t] + penalty)
                    postings.append((name, weight, bm))

    def score(self, query, eligible):
        counts = Counter(_pairs(query) if self.pairs else query)
        weights = _normalized(counts, self.idf, self.unseen)
        cosine, bm25 = defaultdict(list), defaultdict(list)
        for t, weight in weights.items():
            entries = self.lists.get(t, ())
            if self.pairs:
                for name, w in entries:
                    if name in eligible:
                        cosine[name].append(w * weight)
            else:
                repetitions = counts[t]
                for name, w, bm in entries:
                    if name in eligible:
                        cosine[name].append(w * weight)
                        bm25[name].append(bm * repetitions)
        return ({name: min(1.0, _total(terms)) for name, terms in cosine.items()},
                {name: _total(terms) for name, terms in bm25.items()})


def _masks(query):
    masks = {}
    for i, token in enumerate(query):
        masks[token] = masks.get(token, 0) | (1 << i)
    return masks


def _distance(masks, length, tokens):
    """Myers bit-vector Levenshtein with unit costs and arbitrary-width integers."""
    if not length:
        return len(tokens)
    last_bit = 1 << (length - 1)
    positive, negative, cost = -1, 0, length
    for t in tokens:
        matches = masks.get(t, 0)
        vertical = matches | negative
        horizontal = (((matches & positive) + positive) ^ positive) | matches
        up = negative | ~(horizontal | positive)
        down = positive & horizontal
        cost += bool(up & last_bit) - bool(down & last_bit)
        up = (up << 1) | 1
        positive = (down << 1) | ~(vertical | up)
        negative = up & vertical
    return cost


class Index:
    """Read-only snapshot. Indexing and scoring require no pairwise matrix."""

    def __init__(self, docs: dict[str, tuple[str, ...]]):
        self._docs = dict(docs)
        self._exact = defaultdict(list)
        for name, tokens in self._docs.items():
            if not isinstance(name, str) or not name:
                raise ValueError("Expected a nonempty document pseudonym")
            _validate(tokens)
            if tokens:
                self._exact[tokens].append(name)
        self._names = frozenset(self._docs)
        self._words = _Postings(self._docs)
        self._pairs = _Postings(self._docs, pairs=True)

    def top(self, query: tuple[str, ...], eligible: set[str], k=10
            ) -> dict[str, list[tuple[str, float]]]:
        """Return at most k positive results per method, including short lists."""
        _validate(query)
        if type(k) is not int or k < 0:
            raise ValueError("k must be a nonnegative integer")
        if not isinstance(eligible, (set, frozenset)) or not eligible <= self._names:
            raise ValueError("Eligibility must be a subset of indexed pseudonyms")
        if not k or not query or not eligible:
            return {method: [] for method in METHODS}

        limit = max(k, WINDOW)
        identical = [d for d in self._exact.get(query, ()) if d in eligible]
        words, bm25 = self._words.score(query, eligible)
        pairs, _ = self._pairs.score(query, eligible)
        ranks = {
            "exact": [(identical[0], 1.0)] if len(identical) == 1 else [],
            "bm25": _rank(bm25, limit),
            "tfidf": _rank(words, limit),
            "bigram": _rank(pairs, limit),
        }
        pool = {name for ranking in ranks.values() for name, _ in ranking[:WINDOW]}
        masks = _masks(query)
        edit = {}
        for name in pool:
            tokens = self._docs[name]
            distance = _distance(masks, len(query), tokens)
            width = max(len(query), len(tokens))
            if distance < width:
                edit[name] = (width - distance) / width
        ranks["edit"] = _rank(edit, limit)
        votes = defaultdict(list)
        for ranking in ranks.values():
            for rank, (name, _) in enumerate(ranking[:WINDOW], 1):
                votes[name].append(1.0 / (RRF_OFFSET + rank))
        ranks["rrf"] = _rank({name: _total(v) for name, v in votes.items()}, k)
        return {method: ranks[method][:k] for method in METHODS}
