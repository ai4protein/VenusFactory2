"""Outcome-blind journal exposure audit, separate from lag eligibility.

The four inventories cover the salience pilot, editor study, reset census and
GeneRIF scope survey, including their rejected rows. They supplement the prior
fitting/evaluation and version-family exclusions. Exact NLM keys cannot identify
a renamed journal with a different key or fill gaps in earlier inventories.
No projection row is deserialized. Only the journal column is decoded after
authenticating the page. This module never follows a path from the page data.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
PUBLIC = HERE.parent
CACHE = HERE.parents[3]
PAGES = 180
CENSUSES = {
    "salience": ("salience-study", "salience-validation",
                 "7b37c79d0562274b133d42bd7e7db2d84823ea0d70bbc82decee5ee4c588d024"),
    "editor": ("venue-editor", "venue-validation",
               "3eacbeacfd4e2a8129c075d205ee0d4531ee32c44b0f62972a6341caec9eefcb"),
    "reset": ("reset-study", "reset-validation",
              "c59fed79d1f04afedfb47271c191ee6e3fa63d72a2b0c6ca415e06dc3ec2a207"),
}
SCOPE_LOG = "ac5542d48ca18bad6fe1882bb5744462eaf1726968fdfdea10d10408d0a8734c"
HEX = re.compile(r"[0-9a-f]{64}")
FIELDS = {key: re.compile(rb'(?:\{|,)\s*"'+key+rb'"\s*:\s*"([0-9a-f]{64}|)"(?=\s*[,}])')
          for key in (b"journal", b"venue")}


def _require(ok, error):
    if not ok:
        raise ValueError("Historical venue audit: "+error)


def _digest(data):
    return sha256(data).hexdigest()


def _read(root, parts, expected, public=False):
    # All path elements are generated from fixed names and verified counts.
    path = root
    for part in parts:
        _require(part not in ("", ".", "..") and re.fullmatch(r"[-.a-z0-9_]+", part), "path")
        path = path/part
        _require(not path.is_symlink() and not getattr(path, "is_junction", lambda: False)(),
                 "indirect input")
    _require(path.is_file(), "missing input")
    raw = path.read_bytes()
    if public:
        raw = raw.replace(b"\r\n", b"\n")
    _require(_digest(raw) == expected, "input digest")
    return raw


def _column(raw, field, count):
    # These pinned projections are arrays of flat objects (no object-valued
    # fields). Nested numerical arrays do not contain braces.
    _require(field in FIELDS and raw.count(b"{") == raw.count(b"}") == count, "page shape")
    values = FIELDS[field].findall(raw)
    _require(len(values) == count and raw.count(b'"'+field+b'"') == count, "journal column")
    return Counter(v.decode("ascii") for v in values)


def _year(root, folder, year, count, manifest_hash):
    _require(re.fullmatch("[0-9]{4}", year) and type(count) is int and count > 0, "census year")
    manifest = json.loads(_read(root, (folder, year+"-pages.json"), manifest_hash))
    result = Counter()
    for start in range(0, count, PAGES):
        name = f"{year}-{start//PAGES:04d}.json"
        _require(name in manifest, "missing receipt")
        ticket = json.loads(_read(root, (folder, "receipts", name), manifest.pop(name)))
        page = _read(root, (folder, "inputs", name), ticket["inputs"])
        result.update(_column(page, b"journal", min(PAGES, count-start)))
    _require(not manifest and result.total() == count, "census rows")
    return result


def _census(study):
    archive, folder, expected = CENSUSES[study]
    info = json.loads(_read(PUBLIC, (archive, "inventory.json"), expected, public=True))
    result = Counter()
    for year, entry in info["yearly" if study == "editor" else "years"].items():
        if study == "salience":
            count, manifest = entry["raw"], info["manifests"][year]
        else:
            count = sum(entry["flow" if study == "editor" else "exclusions"].values())
            manifest = entry["manifest"]
        result.update(_year(CACHE, folder, year, count, manifest))
    return result


def _scope():
    log = json.loads(_read(PUBLIC, ("action-credit", "scope_log.json"), SCOPE_LOG, public=True))
    receipts = {r["page"]: r["projection"] for r in log
                if r["stage"] == "success" and r["page"] != "hierarchy"}
    result = Counter()
    for i in range(200):
        name = f"batch-{i:04d}"
        _require(name in receipts, "missing scope receipt")
        page = _read(CACHE, ("index-frame-validation", "scope", name+".json"), receipts.pop(name))
        result.update(_column(page, b"venue", PAGES))
    _require(not receipts and result.total() == 36_000, "scope rows")
    return result


def inventory():
    """Return private journal sets and a public count/digest per source."""
    surveys, summary = {}, {}
    for name in (*CENSUSES, "scope"):
        counts = _scope() if name == "scope" else _census(name)
        surveys[name] = frozenset(counts).difference({""})
        blob = (json.dumps(sorted(surveys[name]), separators=(",", ":"))+"\n").encode()
        summary[name] = dict(records=counts.total(), missing=counts[""],
                             journals=len(surveys[name]), digest=_digest(blob))
    return surveys, summary


def load():
    """Use only the four frozen, anonymous historical journal columns."""
    return inventory()[0]


def summarize(venues, surveys, training=()):
    """Count overlap with prior inputs. Pass one venue key per current record.

    Optional training is prior[4]. These are descriptive intersections and
    have no effect on the declared selection. Unknown keys stay separate.
    """
    labels = (*CENSUSES, "scope")
    _require(set(surveys) == set(labels), "survey roster")
    counts = Counter(venues)
    missing = counts.pop("", 0)
    fitted = frozenset(training)
    groups = {label: surveys[label] for label in labels}
    groups["training"] = fitted
    for group in (counts, *groups.values()):
        _require(all(type(v) is str and HEX.fullmatch(v) for v in group), "journal key")

    def measure(keys):
        return dict(journals=len(keys), records=sum(counts[k] for k in keys),
                    ten_or_more=sum(counts[k] >= 10 for k in keys))

    observed = set(counts)
    any_survey = observed.intersection(set().union(*surveys.values()))
    exclusive = {}
    for k in observed:
        name = "+".join(label for label in groups if k in groups[label]) or "none"
        exclusive.setdefault(name, set()).add(k)
    return dict(missing=missing, known=measure(observed),
                overlaps={name: measure(observed.intersection(g)) for name, g in groups.items()},
                any_survey=measure(any_survey), outside_surveys=measure(observed-any_survey),
                outside_surveys_and_training=measure(observed-any_survey-fitted),
                intersections={k: measure(v) for k, v in sorted(exclusive.items())})


if __name__ == "__main__":
    print(json.dumps(inventory()[1], sort_keys=True))
