"""Verify the identity history privately. No relevance labels."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
HOME = ROOT.parent / "salience-validation"
sys.path.insert(0, str(HERE.parent / "editor-support" / "availability"))
import projection as old


def history():
    ids, names = old.history()
    old.check((len(ids), len(names)) == (2191089, 1938631))
    groups, digest = old.acquire(False)
    old.check(digest == "25aa20ace8e02f52261badfc74885a1e087b7a80e52e41c9ebca2ba5ad691730")
    freq = Counter(i for q, i in groups["union"])
    keys = sorted((i for i, n in freq.items() if n == 1 and i not in ids), key=int)
    titles = old.titles(keys, False)
    old.check(len(freq) == 6211 and len(titles) == len(keys) == 1298)
    ids.update(freq.keys())
    names.update(titles.values())
    return ids, names


def fingerprint(ids, names):
    return dict(identifiers=len(ids), available_titles=len(names),
                roster=old.audit.f.h.roster_hash(ids),
                titles=sha256(b"".join(sorted(names))).hexdigest())


if __name__ == "__main__":
    HOME.mkdir(exist_ok=True)
    report = fingerprint(*history())
    blob = old.audit.f.h.canonical(report)
    path = HOME/"history.json"
    if not path.exists():
        with path.open("xb") as f:
            f.write(blob)
    old.check(path.read_bytes() == blob)
    print(json.dumps(report, indent=2))
