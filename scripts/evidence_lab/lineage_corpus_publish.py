"""Publish aggregate, identity-free receipts and verify the resulting manifest."""
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import re

from scripts.evidence_lab import lineage_corpus_history as h, lineage_corpus_check as audit


PUBLIC = ("source.jsonl", "pilot.json", "plan.json", "selection.json", "requests.jsonl",
          "inventory.json", "verification.json")
LOCAL = ("README.md", "PROTOCOL.md")
CODE = ("scripts/evidence_lab/lineage_corpus.py",
        "scripts/evidence_lab/lineage_corpus_history.py",
        "scripts/evidence_lab/lineage_corpus_fetch.py",
        "scripts/evidence_lab/lineage_corpus_check.py",
        "scripts/evidence_lab/lineage_corpus_publish.py",
        "tests/rsi/test_lineage_corpus.py", "tests/rsi/test_lineage_corpus_check.py")
BASE = Path(__file__).resolve().parents[2]
MANIFEST = "public_manifest.json"
require = h.require


def _fingerprint(data):
    return {"sha256":h.digest(data), "bytes":len(data)}


def _read(path):
    return h.read(path).replace(b"\r\n", b"\n")


def _ledger(raw):
    """Only release transport evidence. Never release URLs, private paths or payloads."""
    events = [h.titles._load(line) for line in raw.splitlines(keepends=True)]
    core = {"plan", "selection", "year", "endpoint", "request", "attempt", "phase", "at"}
    extras = {"request":set(), "failure":{"status","error","delay","body"},
              "success":{"status","projection","returned","body","bytes"}}
    summary = {}
    starts = []
    for event in events:
        phase = event["phase"]
        year = event["year"]
        endpoint = event["endpoint"]
        require(phase in extras and set(event) == core | extras[phase]
                and year in audit.YEARS and endpoint in {"search", "references"},
                "Unrecognized public receipt fields")
        for name in ("plan","selection","request","body","projection"):
            if event.get(name) is not None:
                require(re.fullmatch("[a-f0-9]{64}", event[name]), "Non-digest transport metadata")
        for name in ("attempt","status","returned","bytes","delay"):
            if event.get(name) is not None:
                require(type(event[name]) is int, "Invalid transport field")
        at = datetime.fromisoformat(event["at"])
        require(at.utcoffset() is not None, "Missing receipt time zone")
        row = summary.setdefault(year, {}).setdefault(endpoint, dict(attempts=0, pages=0,
                    failures=Counter(), returned=0, recovered=0))
        if phase == "request":
            starts.append(at)
            row["attempts"] += 1
        elif phase == "failure":
            require(re.fullmatch("[A-Za-z]+",event["error"]), "Unexpected error name")
            row["failures"][event["error"]+"_"+str(event["status"])] += 1
        else:
            row["pages"] += 1
            row["recovered"] += int(event["attempt"] > 1)
            row["returned"] += event["returned"]
    gaps = [(b-a).total_seconds() for a,b in zip(starts, starts[1:])]
    require(gaps and min(gaps) >= .75, "Request start interval")
    return {"years":summary, "minimum_start_gap_ms":round(1000*min(gaps), 3)}


def _package(doc, folder=None):
    allowed = (*PUBLIC, *LOCAL)
    data = {name:_read(doc/name) for name in allowed}
    if folder is not None:
        base = h.directory(Path(folder)/"public")
        for name in PUBLIC:
            require(data[name]==h.read(base/name), "Stale public acquisition record")
    inventory = json.loads(data["inventory.json"])
    checked = json.loads(data["verification.json"])
    plan = json.loads(data["plan.json"])["policy"]
    require(checked["transport"] == _ledger(data["requests.jsonl"]), "Transport summary")
    for y in audit.YEARS:
        receive = checked["transport"]["years"][y]
        verify = checked["audit"][y]
        require(receive["search"]["returned"] == inventory["years"][y]["hits"]
                and receive["references"]["returned"] == inventory["years"][y]["references"]
                and all(verify[k] == inventory["years"][y][k] for k in
                        ("topics","references","queries","candidates","assignment_sha256","titles_sha256"))
                and "numerical" not in verify, "Unexpected inventory evidence")
    for key, name in (("plan","plan.json"), ("selection","selection.json"), ("receipts","requests.jsonl")):
        require(h.digest(data[name]) == inventory["summary"][key], "Transport chain")
    for key, name in (("pilot","pilot.json"), ("protocol","PROTOCOL.md"), ("supplement","source.jsonl")):
        require(h.digest(data[name]) == plan[key], "Preflight chain")
    for module, digest in plan["sources"].items():
        require(re.fullmatch("[a-z_]+",module) and
                h.digest(_read(BASE/"scripts"/"evidence_lab"/(module+".py"))) == digest,
                "Frozen source changed")
    return dict(files={k:_fingerprint(data[k]) for k in allowed},
                sources={k:_fingerprint(_read(BASE/k)) for k in CODE})


def verify_public(folder=None, docs=h.DOCS):
    """Validate published checksums and optionally the byte-identical local receipts."""
    expected = _read(docs/MANIFEST)
    require(expected == h.canonical(_package(docs, folder)), "Incorrect aggregate manifest")
    return h.digest(expected)


def _write(path, raw):
    if not path.exists():
        with path.open("xb") as fp:
            fp.write(raw)
    require(h.read(path)==raw, "Refuse to replace earlier evidence")


def publish():
    folder = h.directory(h.ROOT)
    public = h.directory(folder/"public")
    doc = h.directory(h.DOCS)
    require(set(p.name for p in public.iterdir()) in
            (set(PUBLIC), set(PUBLIC)-{"verification.json"}), "Unexpected inventory files")
    audit_results = audit.verify(folder)
    evidence = dict(audit=audit_results, transport=_ledger(h.read(public/"requests.jsonl")))
    _write(public/"verification.json", h.canonical(evidence))
    for name in PUBLIC:
        _write(doc/name, h.read(public/name))
    _write(doc/MANIFEST, h.canonical(_package(doc,folder)))
    return verify_public(folder)


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["--publish"]:
        print(publish())
    elif not sys.argv[1:]:
        print(verify_public())
    else:
        raise SystemExit("No arguments to check or --publish to bind metadata receipts")
