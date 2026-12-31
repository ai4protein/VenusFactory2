"""Public discovery of browser profiles. Never opens a user model, job or input file."""
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
from unicodedata import normalize

INDEX = Path(__file__).resolve().parents[2] / "frontend" / "public" / "assets" / "pfam.json"
TYPES = {
    "domain": "domain 结构域", "family": "family 家族", "repeat": "repeat 重复单元",
    "coiled_coil": "coiled coil 卷曲螺旋", "conserved_site": "conserved site 保守位点",
}
KEY = re.compile(r"PF[0-9]{5}(?:\.[1-9][0-9]*)?")


class IndexUnavailable(Exception):
    """The generated catalog must be published as a complete set."""


def _clean(value):
    return re.sub(r"[-_\s]+", " ", normalize("NFKC", value).lower()).strip()


@dataclass(frozen=True)
class Entry:
    data: dict
    release: dict
    terms: tuple
    text: str

    def card(self):
        p = self.data
        return {
            "id": p["id"], "name": p["name"], "version": p["version"],
            "description": p["label"], "description_zh": p["zh"],
            "category": p["group"], "entry_type": p["kind"],
            "source": "pfam", "visibility": "public", "interpro": p["interpro"],
            "related_pmid": p["relatedPmid"], "node_kind": "profile", "model_type": "profile",
            "execution": "browser", "input_kind": "fixed_reference",
            "available": True, "predictable": False,  # no server-side prediction job
            "panel": p["panel"], "reference_count": self.release["references"],
            "page": p["page"], "detail_url": "/api/model-platform/profiles/" + p["version"],
        }


def _require(condition):
    if not condition:
        raise IndexUnavailable()


@lru_cache(maxsize=1)
def _load(path, stamp, size):
    # Only the deployment's generated index is read. User input never forms a path.
    _require(0 < size <= 16_000_000)
    raw = path.read_bytes()
    _require(len(raw) == size)
    doc = json.loads(raw)
    _require(doc["schema"] == 1 and doc["collection"] == "VenusFactory2 Pfam profiles")
    _require(doc["engine"] == "plan7-unilocal-viterbi")
    _require(all(isinstance(pair, list) and len(pair) == 2
                 and all(isinstance(label, str) and label.strip() for label in pair)
                 for pair in doc["groups"].values()))
    panels = {panel["panel"]: panel for panel in doc["releases"]}
    rows = doc["profiles"]
    _require(len(panels) == len(doc["releases"]) == doc["panels"] and len(rows) == doc["count"] > 0)
    _require(Counter(row["panel"] for row in rows) == {k: p["profiles"] for k, p in panels.items()})
    for key in ("id", "interpro", "relatedPmid", "weightSha256", "parameterSha256"):
        _require(len({row[key] for row in rows}) == len(rows))
    entries = {}
    for p in rows:
        identity = p["id"]
        _require(re.fullmatch(r"PF[0-9]{5}", identity) and KEY.fullmatch(p["version"])
                 and p["version"].startswith(identity + ".")
                 and re.fullmatch(r"IPR[0-9]{6}", p["interpro"])
                 and re.fullmatch(r"[1-9][0-9]*", p["relatedPmid"]))
        _require(p["page"] == "/models/profiles?profile=" + identity)
        release = panels[p["panel"]]
        _require(p["matchStates"] > 0 and p["seedSequences"] > 0)
        refs = p["crossReferences"]
        _require(0 < len(refs) <= release["references"] and len({r["id"] for r in refs}) == len(refs))
        _require(all(set(r) == {"gene", "id", "label"} and
                     all(isinstance(s, str) and s.strip() for s in r.values()) for r in refs))
        for digest in (p["weightSha256"], p["parameterSha256"], release["sha256"]):
            _require(re.fullmatch("[0-9a-f]{64}", digest))
        terms = tuple(_clean(p[k]) for k in ("id", "version", "name", "interpro", "relatedPmid"))
        records = [r[k] for r in refs for k in ("gene", "id", "label")]
        terms_all = [*terms, p["label"], p["zh"], *records, TYPES[p["kind"]],
                     *doc["groups"][p["group"]], "Pfam HMM 隐马尔可夫模型"]
        entries[identity] = Entry(p, release, terms, _clean(" ".join(terms_all)))
    return entries, tuple(doc["groups"]), sha256(raw).hexdigest()


def _index():
    try:
        status = INDEX.stat()
        return _load(INDEX, status.st_mtime_ns, status.st_size)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
        raise IndexUnavailable() from None


def catalog(query="", category="", source="", mine=False, kind="", offset=0, limit=24, model_type=""):
    """Opt-in view. Keep the established server catalog and its offsets unchanged."""
    entries, groups, checksum = _index()
    raw = normalize("NFKC", query).strip()
    term = _clean(raw)
    words = term.split()
    by_id = re.fullmatch(r"(?:pf[0-9]{5}(?:\.[0-9]+)?|ipr[0-9]{6})", term)
    hits = []
    eligible = (not mine and source in ("", "pfam") and kind in ("", "profile")
                and model_type in ("", "profile"))
    if eligible and not (raw and (not term or re.fullmatch("__.*__", raw))):
        for row in entries.values():
            if by_id:
                if term not in row.terms:
                    continue
            elif not all(word in row.text for word in words):
                continue
            hits.append(row)
    if term:
        hits.sort(key=lambda row: 0 if term in row.terms else 1 if any(
            k.startswith(term) for k in row.terms) else 2)
    counts = Counter(row.data["group"] for row in hits)
    filtered = [row for row in hits if not category or row.data["group"] == category]
    return {
        "items": [row.card() for row in filtered[offset:offset + limit]],
        "total": len(filtered), "registered": 0 if mine else len(entries),
        "categories": {group: counts[group] for group in groups},
        "index_sha256": checksum, "unavailable_sources": [], "unavailable_tools": [],
    }


def detail(identity):
    """Resolve either the current Pfam accession or its exact published revision."""
    key = identity.upper()
    if len(identity) > 32 or not KEY.fullmatch(key):
        raise FileNotFoundError()
    entries, _, checksum = _index()
    row = entries.get(key.partition(".")[0])
    if row is None or key not in (row.data["id"], row.data["version"]):
        raise FileNotFoundError()
    p = row.data
    return {
        **row.card(), "index_sha256": checksum, "release": dict(row.release),
        "match_states": p["matchStates"], "seed_sequences": p["seedSequences"],
        "profile_sha256": p["weightSha256"], "parameter_sha256": p["parameterSha256"],
        "cross_references": [dict(item) for item in p["crossReferences"]],
    }
