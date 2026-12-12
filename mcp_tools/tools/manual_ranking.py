"""Optional local ranking of platform help. No external text or code is loaded."""

import hashlib
import json
import math
import os
from collections import Counter
from pathlib import Path

TOPICS = frozenset(("start", "agent", "scientist", "researcher", "library", "settings", "faq"))
LANGUAGES = ("en", "zh")
FEATURES = (
    "heading",
    "body",
    "section",
    "rare_heading",
    "rare_body",
    "rare_section",
    "heading_fraction",
    "short_text",
    "literal_section",
)
BASE = (3, 1, 2, 0, 0, 0, 0, 0, 0)
ENV = "VENUS_MANUAL_RANKING"
FORMAT = "venus.manual-ranking.v1"


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def corpus(catalog, documents):
    return digest([catalog, documents, FEATURES])


def baseline():
    return {lang: list(BASE) for lang in LANGUAGES}


def valid(weights):
    return (
        isinstance(weights, dict)
        and set(weights) == set(LANGUAGES)
        and all(
            isinstance(v, list) and len(v) == len(BASE) and any(v) and all(type(n) is int and 0 <= n <= 16 for n in v)
            for v in weights.values()
        )
    )


def _unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate ranking field")
    return fields


def load_profile(lang, fingerprint):
    """Only an explicitly configured local projection may change rankings."""
    raw = os.environ.get(ENV)
    if not raw:
        return None
    try:
        path = Path(raw)
        if not path.is_absolute() or path.is_symlink() or not path.is_file():
            return None
        with path.open("rb") as f:
            data = f.read(4097)
        if len(data) > 4096:
            return None
        doc = json.loads(data.decode("utf-8"), object_pairs_hook=_unique_fields)
        if not isinstance(doc, dict) or set(doc) != {"schema", "corpus", "weights", "sha256"}:
            return None
        seal = doc.pop("sha256")
        if (
            doc["schema"] != FORMAT
            or not valid(doc["weights"])
            or digest(doc) != seal
            or not isinstance(doc["corpus"], dict)
            or doc["corpus"].get(lang) != fingerprint
        ):
            return None
        return doc["weights"][lang], seal
    except (ValueError, OSError, TypeError, RecursionError):
        return None


def vectorize(ranked, words, section_words, tokenize):
    """Only permute help entries in their existing slots. Keep all other positions fixed."""
    info = {}
    for i, (_, row) in enumerate(ranked):
        if row["section"] in TOPICS:
            info[i] = (tokenize(row["heading"]), tokenize(row["content"]), section_words[row["section"]])
    frequency = Counter(w for _, body, _ in info.values() for w in words & body)
    rare = {w: round(math.log((1 + len(info)) / (1 + frequency[w])), 6) for w in words}

    def strength(tokens):
        return round(math.fsum(rare[w] for w in words & tokens), 6)

    out = {}
    for i, (heading, body, section) in info.items():
        h, b, s = (len(words & x) for x in (heading, body, section))
        out[i] = (
            h,
            b,
            s,
            strength(heading),
            strength(body),
            strength(section),
            round(2 * h / max(1, len(heading)), 6),
            round(b / math.sqrt(1 + len(body) / 30), 6),
            int(ranked[i][1]["section"] in words),
        )
    return out


def order(vectors, weights):
    # Stable sorting preserves the existing tie order. Only the original
    # candidates participate, so a profile cannot introduce a new document.
    return sorted(vectors, key=lambda i: -sum(x * w for x, w in zip(vectors[i], weights, strict=True)))
