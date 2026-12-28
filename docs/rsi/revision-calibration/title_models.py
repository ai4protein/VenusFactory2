"""Fixed, local title rankers for an offline screening calibration.

Projection is binary. A feature ID is the first four SHA-256 digest bytes
of an ASCII string, read as an unsigned big-endian integer. Channels have
separate vocabularies; collisions within a channel count as one presence.
The model keeps numerical weights only. There is no text or feature cache.

For each of the three channels and each training feature, let c_y count
documents containing it among the n_y documents in class y. Its weight is

  log((c_1+1)/(n_1-c_1+1)) - log((c_0+1)/(n_0-c_0+1)).

Only present features contribute. Unseen features have weight zero.
The fourth method fits a logistic model to binary word vectors divided
by their L2 norm, with zero for an empty vector. See _logistic for the
fixed online schedule. Ranking uses logits since sigmoid is monotone.
"""
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from math import exp, fsum, log, sqrt
import re
from types import MappingProxyType


Projection = list[list[int]]
Weights = Mapping[int, float]


def _feature(token: str) -> int:
    return int.from_bytes(sha256(token.encode("ascii")).digest()[:4], "big")


def project(text: str) -> Projection:
    """Return sorted unique IDs for words, word pairs and character triples.

    Lowercase first, then keep ASCII alphanumeric runs and separate them
    by one space. Adjacent words are joined by that space. Character
    trigrams include internal spaces and have no boundary padding.
    """
    if type(text) is not str:
        raise ValueError("Expected a title string")
    words = re.findall("[a-z0-9]+", text.lower())
    normalized = " ".join(words)
    return [
        sorted({_feature(w) for w in words}),
        sorted({_feature(a + " " + b) for a, b in zip(words, words[1:])}),
        sorted({_feature(normalized[i:i+3]) for i in range(len(normalized)-2)}),
    ]


def _validate(row: Projection) -> None:
    if type(row) is not list or len(row) != 3:
        raise ValueError("Expected three projected channels")
    for channel in row:
        if type(channel) is not list:
            raise ValueError("Expected a list of feature IDs")
        last = -1
        for key in channel:
            if type(key) is not int or not last < key < 2**32:
                raise ValueError("Expected sorted unique unsigned 32-bit feature IDs")
            last = key


def _odds(samples, channel: int, sizes) -> Weights:
    counts = (Counter(), Counter())
    for row, label in samples:
        counts[label].update(row[channel])
    negative, positive = counts
    n0, n1 = sizes
    weights = {}
    for key in negative.keys() | positive.keys():
        a, b = positive[key], negative[key]
        weights[key] = log(((a + 1) * (n0 - b + 1)) / ((n1 - a + 1) * (b + 1)))
    return MappingProxyType(weights)


def _dot(weights: Weights, keys: list[int]) -> float:
    return fsum(weights.get(key, 0.0) for key in keys)


def _norm(keys: list[int]) -> float:
    return 1.0 / sqrt(len(keys)) if keys else 0.0


def _logistic(samples) -> tuple[Weights, float]:
    """Five online passes from zero, unpenalized intercept, L2 rate 0.001.

    Sort the input indices by SHA-256 of ASCII "pass:index" independently
    for each pass, both indices zero-based. At global step t starting at
    zero use eta = 0.2 / sqrt(1 + t / 1000) and r = label - sigmoid(logit).
    Update b += eta*r and w = (1 - 0.001*eta)*w + eta*r*x. The common
    scale implements shrinkage even for absent features in sparse updates.
    """
    rows = [(row[0], _norm(row[0]), label) for row, label in samples]
    raw = {}
    scale, intercept = 1.0, 0.0
    step = 0
    for epoch in range(5):
        order = sorted(range(len(rows)), key=lambda i: sha256(f"{epoch}:{i}".encode("ascii")).digest())
        for index in order:
            keys, norm, label = rows[index]
            margin = intercept + scale * _dot(raw, keys) * norm
            e = exp(-abs(margin))
            probability = (1.0 if margin >= 0 else e) / (1.0 + e)
            eta = 0.2 / sqrt(1 + step / 1000)
            step += 1
            residual_step = eta * (label - probability)
            intercept += residual_step
            scale *= 1 - 0.001 * eta
            if scale < 1e-40:
                raw = {k: scale * v for k, v in raw.items()}
                scale = 1.0
            increment = residual_step * norm / scale
            for key in keys:
                raw[key] = raw.get(key, 0.0) + increment
    return MappingProxyType({key: value * scale for key, value in raw.items()}), intercept


@dataclass(frozen=True, slots=True, repr=False)
class Model:
    odds: tuple[Weights, ...]
    words: Weights
    intercept: float

    def rank(self, pool: list[Projection]) -> list[list[int]]:
        """Return four best-to-worst slot lists; take [:2] on any list.

        Output order: word odds, adjacent word-pair odds, character
        trigram odds, then logistic regression. Ties favor earlier slots.
        No labels are accepted and scoring never revises the model.
        """
        if type(pool) is not list or len(pool) != 8:
            raise ValueError("Expected eight projected titles")
        for row in pool:
            _validate(row)
        scores = [[_dot(weights, row[j]) for row in pool]
                  for j, weights in enumerate(self.odds)]
        scores.append([self.intercept + _dot(self.words, row[0]) * _norm(row[0]) for row in pool])
        return [sorted(range(8), key=lambda i: (-values[i], i)) for values in scores]


def fit(samples: list[tuple[Projection, int]]) -> Model:
    """Fit only on nonempty labeled training samples in their supplied order."""
    if type(samples) is not list or not samples:
        raise ValueError("Expected a nonempty training list")
    sizes = [0, 0]
    for sample in samples:
        if type(sample) is not tuple or len(sample) != 2:
            raise ValueError("Expected a projection and label pair")
        row, label = sample
        if type(label) is not int or label not in (0, 1):
            raise ValueError("Expected a binary integer label")
        _validate(row)
        sizes[label] += 1
    odds = tuple(_odds(samples, j, sizes) for j in range(3))
    words, intercept = _logistic(samples)
    return Model(odds, words, intercept)
