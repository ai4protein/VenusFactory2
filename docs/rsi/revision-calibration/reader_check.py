"""Verify both the as-run and the corrected reader without changing a decision."""
import json
from datetime import datetime, timezone
from pathlib import Path

from evolve import HERE, LIB, OUTPUTS, adapter, signature, verify
from rounds import need, pack, sha


ORIGINAL = "084e5cb47316bf84ddf1914c3bfe3ced205a8a5ce6c17a98bb165d1208d63d03"
ORIGINAL_METHOD = "427b5a27c334cdf7a07740df8fb01e832ca1f9a065e0648601e3765eaa99a4f8"
WRONG = b"receipts,events,attempts = (rows(n) for n in OUTPUTS[:3])"
RIGHT = b'receipts,attempts,events = (rows(n) for n in OUTPUTS[:3])'


def author_signature(pin):
    # Reconstruct the exact original code bytes from the documented one-line diff.
    paths = [HERE/name for name in ("PROTOCOL.md","AMENDMENT.md","SAMPLING.md","rounds.py",
             "brief.py","evolve.py","release.py","oracle.py","assess.py","diagnostics.py",
             "contrast.py","title_models.py")]
    paths.extend(LIB/"agent/scientist/evidence_lab"/name for name in (
        "revision_calibration.py","offline_replay.py","return_policy.py"))
    paths.extend(HERE.parent/"catalog-review"/name for name in ("access.py","adapter.py"))
    paths.extend(HERE.parent/name for name in adapter.PINS)
    data = {p.name:p.read_bytes() for p in paths}
    need(len(data)==len(paths) and data["evolve.py"].count(RIGHT)==1)
    data["evolve.py"]=data["evolve.py"].replace(RIGHT,WRONG)
    return sha(pack({k:sha(v) for k,v in data.items()}|{"development":pin}))


def audit():
    original = (HERE/"authorship.lock").read_bytes()
    need(sha(original)==ORIGINAL)
    first = json.loads(original)
    second = json.loads((HERE/"frozen.lock").read_bytes())
    need(first["panel"]==second["panel"])
    need(first["method"]==ORIGINAL_METHOD==author_signature(first["panel"]))
    need(second["method"]==signature(first["panel"]) and second["author_lock"]==ORIGINAL)
    need(first["outputs"]==second["outputs"]==
         {k:sha((HERE/k).read_bytes()) for k in OUTPUTS})
    need(datetime.fromisoformat(first["utc"]) < datetime.fromisoformat(second["utc"]))


def correct():
    old = (HERE/"frozen.lock").read_bytes()
    need(sha(old)==ORIGINAL and not (HERE/"calibration.jsonl").exists())
    original = json.loads(old)
    need(original["method"]==author_signature(original["panel"])==ORIGINAL_METHOD)
    revised = dict(original,author_lock=ORIGINAL,method=signature(original["panel"]))
    result = verify(revised["panel"],revised)
    need(len(result["lines"])==9 and pack(result)==(HERE/"programs.json").read_bytes())
    revised["utc"]=datetime.now(timezone.utc).isoformat()
    with (HERE/"authorship.lock").open("xb") as f:
        f.write(old)
    need((HERE/"authorship.lock").read_bytes()==(HERE/"frozen.lock").read_bytes()==old)
    (HERE/"frozen.lock").write_bytes(pack(revised))
    audit()
    print("Corrected reader",revised["method"])
    print("Verified before calibration",sha(pack(revised)))


if __name__=="__main__":
    audit()
