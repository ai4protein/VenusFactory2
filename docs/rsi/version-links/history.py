"""Rebuild the exclusion sets for version linkage from offline bibliographic projections.

Do not filter the old survey by eligibility. Every sampled title and DOI is a
possible alias. Journal sets retain the original fitting and assessment roles.
"""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import re
import sys


HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parent / "action-credit"
CACHE = HERE.parents[3] / "index-frame-validation"
FRAME = "7ee4d1e916f1abc4e209ca08a709be632abcc7e760f8d0e23e3f0d610162ac36"
SOURCE = "3941791a989d4279f4b00af37d6855d164ffe4f76d7e8228882baf721a609a5a"
SCOPE = "26cf7dbfd410e6b1ab3ec98ba3a4d2c2781ed9fc85dfcc2183468d04f61861e0"
RECEIPTS = "ac5542d48ca18bad6fe1882bb5744462eaf1726968fdfdea10d10408d0a8734c"
HEX = re.compile(r"[0-9a-f]{64}")
PMID = re.compile(r"[1-9][0-9]{0,9}")


def require(ok, reason):
    if not ok:
        raise ValueError("History check failed at " + reason)


def read(path, expected, public=False):
    require(path.is_file() and not path.is_symlink(), "missing or indirect input")
    data = path.read_bytes()
    if public:
        data = data.replace(b"\r\n", b"\n")
    require(sha256(data).hexdigest() == expected, path.name)
    return data


def encode(values):
    return (json.dumps(values, separators=(",", ":"), sort_keys=True) + "\n").encode("ascii")


def summary(prior):
    """Use the previous study's decimal ID, binary title and sorted JSON digests."""
    ids, titles, dois, banned, trained = prior
    require(all(type(values) is set for values in prior), "identity sets")
    require(all(type(n) is str and PMID.fullmatch(n) for n in ids), "publication numbers")
    require(all(type(t) is bytes and len(t) == 32 for t in titles), "binary title digests")

    def digest(keys):
        require(all(type(k) is str and HEX.fullmatch(k) for k in keys), "hex digests")
        return sha256(encode(sorted(keys))).hexdigest()

    return dict(identifiers=len(ids), available_titles=len(titles),
                roster=sha256(("\n".join(sorted(ids, key=int)) + "\n").encode("ascii")).hexdigest(),
                titles=sha256(b"".join(sorted(titles))).hexdigest(),
                doi_count=len(dois), doi_hash=digest(dois),
                excluded_journals=len(banned), excluded_hash=digest(banned),
                training_journals=len(trained), training_hash=digest(trained),
                training_banned=len(trained & banned))


def _previous():
    """The legacy loader imports a different top-level module also named history."""
    source = ARCHIVE / "index_frame.py"
    read(source, SOURCE, public=True)
    spec = importlib.util.spec_from_file_location("_version_index_frame", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    saved = sys.path[:]
    # The historical module imports an unrelated inventory as a side effect.
    # The local schema probe also has an inventory. Restore absence as well as
    # present modules so cold and already-populated interpreters behave alike.
    names = ("history","inventory")
    preserved = {k:sys.modules.pop(k) for k in names if k in sys.modules}
    try:
        sys.path.insert(0, str(HERE.parents[2]))
        return module.load_history()
    finally:
        sys.path[:] = saved
        for key in names:
            sys.modules.pop(key,None)
        sys.modules.update(preserved)


def _catalog(blob, frame, previous):
    entries = json.loads(blob)
    require(type(entries) is list and len(entries) == frame["unique"]
            and all(type(n) is str and PMID.fullmatch(n) for n in entries)
            and entries == sorted(set(entries), key=int), "catalog roster")
    catalog = set(entries)
    require(len(previous & catalog) == frame["excluded"]
            and len(catalog)-frame["excluded"] == frame["upper_bound"], "catalog overlap")
    return catalog


def _aliases(folder, pages, scope, catalog, previous, count=36000, size=180):
    """Verify the frozen pages and their concatenation before merging aliases."""
    require(folder.is_dir() and not folder.is_symlink(), "survey directory")
    expected = {f"batch-{i:04d}" for i in range((count+size-1)//size)}
    require(set(pages) == expected, "survey pages")
    numbers, titles, dois = [], set(), set()
    aggregate = sha256(b"[")

    def project(row):
        return row["number"], row["title"], row["doi"]

    for name in sorted(pages):
        data = read(folder/(name+".json"), pages[name])
        require(data.startswith(b"[") and data.endswith(b"]\n"), "page encoding")
        if numbers:
            aggregate.update(b",")
        aggregate.update(data[1:-2])
        rows = json.loads(data, object_hook=project)
        require(len(rows) == min(size, count-len(numbers)), "batch size")
        for number, title, keys in rows:
            require(number in catalog and number not in previous, "survey membership")
            numbers.append(number)
            require(type(title) is str and (not title or HEX.fullmatch(title)), "survey title")
            if title:
                titles.add(bytes.fromhex(title))
            require(type(keys) is list and all(type(k) is str and HEX.fullmatch(k) for k in keys),
                    "survey DOI")
            dois.update(keys)
    aggregate.update(b"]\n")
    require(len(numbers) == len(set(numbers)) == count
            and sha256(encode(numbers)).hexdigest() == scope["sample"], "survey roster")
    require(aggregate.hexdigest() == scope["records"], "survey projections")
    return titles, dois


def load():
    """Return PMID strings, binary title hashes, DOI hashes and two journal hash sets."""
    require(not CACHE.is_symlink(), "indirect catalog")
    frame = json.loads(read(ARCHIVE/"index_capacity.json", FRAME, public=True))
    prior, digest = _previous()
    ids, titles, dois, banned, trained = prior
    require(digest == frame["history"] and len(ids) == 2_581_572, "previous roster")
    catalog = _catalog(read(CACHE/"publications.json", frame["log"][-1]["projected"]), frame, ids)
    scope = json.loads(read(ARCHIVE/"scope.json", SCOPE, public=True))
    events = json.loads(read(ARCHIVE/"scope_log.json", RECEIPTS, public=True))
    pages = {e["page"]: e["projection"] for e in events
             if e["stage"] == "success" and e["page"] != "hierarchy"}
    more_titles, more_dois = _aliases(CACHE/"scope", pages, scope, catalog, ids)
    ids.update(catalog)
    titles.update(more_titles)
    dois.update(more_dois)
    require(len(ids) == 3_342_142, "combined publication count")
    return ids, titles, dois, banned, trained


if __name__ == "__main__":
    print(json.dumps(summary(load()), sort_keys=True))
