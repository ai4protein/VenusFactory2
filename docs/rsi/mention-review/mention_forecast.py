"""Write and independently reproduce all forecasts before any target lookup."""
from __future__ import annotations

from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
import argparse
import json
import os
import re
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import mention_intake as intake
from acquire import HERE, content, digest, encoded, need, path, write
import policies

CORPORA = ("nlm", "med")
INPUTS = ("fit.local", "policy.local", "eligibility.json", "identity.json")


def guard(folder, output, source):
    """An additional check on file access within this interpreter."""
    permits = {folder/n for n in INPUTS}
    permits.update(output/n for n in ("predictions.local", "forecast.lock", "verified.lock"))
    permits.update(source/n for n in ("replay.lock", "prediction.lock", "evaluation.lock",
                                     "admission.json", "design.lock"))
    for g in range(1, 6):
        permits.update(source/(n+str(g)+suffix) for n, suffix in
                       (("verified_g", ".lock"), ("packet_g", ".lock"),
                        ("delivery_g", ".lock"), ("charges_g", ".json")))
    protected = (source, folder, output)
    allowed = {p.resolve() for p in permits}
    for p in permits:
        need(p.resolve() == p and not p.is_symlink())
    need(len(allowed) == len(permits))
    writers = {output/n for n in ("predictions.local", "forecast.lock", "verified.lock")}

    def audit(event, args):
        if event.startswith(("socket.", "urllib.Request", "subprocess.", "os.system")):
            raise PermissionError("Offline run")
        if event == "open" and isinstance(args[0], (str, bytes)):
            file = Path(os.fsdecode(args[0])).resolve()
            if (any(f in file.parents for f in protected) and file not in allowed
                    or file.name in ("hidden.local", "numbers.local", "identity.local", "intersection.local")
                    or file.name.endswith((".xml", ".gz", ".lst"))):
                raise PermissionError("Unlisted input")
            if args[2] & (os.O_CREAT | os.O_TRUNC | os.O_RDWR | os.O_WRONLY) and file not in writers:
                raise PermissionError("Unlisted output")

    sys.addaudithook(audit)


def roles(folder, seal):
    receipt = policies.document(folder, "eligibility.json", seal)
    badge = policies.document(folder, "identity.json", receipt["identity"])
    need(badge["source"] == receipt["archive"] and badge["method"] == intake.signature())
    need(sum(badge["groups"].values()) == receipt["graph"]["articles"] == 4942)
    need(receipt["graph"]["query"] == badge["query"])
    report = receipt["roles"]
    need(digest(encoded(report)) == receipt["reviewed"])
    need(report["admitted"] is True and report["failures"] == [], "Ineligible")
    need(report["articles"] >= 120 and min(report["fit"]) >= 30)
    need(report["targets"]["nlm"] >= 50 and report["targets"]["med"] >= 120)
    return report


def data(folder, seal):
    report = roles(folder, seal)
    pins = report["fingerprints"]
    values = []
    for part in ("fit", "policy"):
        raw = intake.checked(folder, part+".local", pins[part])
        table = json.loads(raw)
        need(encoded(table) == raw)
        values.append(table)
    fit, policy = values
    need(set(policy) == set(CORPORA) and len(fit) == report["articles"])
    need({k: len(v) for k, v in policy.items()} == report["targets"])
    all_ids = [*fit, *policy["nlm"], *policy["med"]]
    need(len(set(all_ids)) == len(all_ids) and all(re.fullmatch("[a-f0-9]{64}", k) for k in all_ids))
    need(all(r["split"] == "test" for r in policy["nlm"].values()))
    need(all(r["split"] in {"trng", "dev", "test"} for r in policy["med"].values()))
    return fit, policy


def serialize(fit, policy, rows, alternate):
    model = policies.reference(fit)
    first, second = policies.histories(rows)
    roster = second if alternate else first
    for corpus in CORPORA:
        current = policy[corpus]
        for i, ticket in enumerate(sorted(current)):
            record = policies.project(i, model, current[ticket], roster, alternate=alternate)
            calculations = {"source": corpus, "index": i, "ticket": ticket, **record}
            yield encoded(calculations)


def freeze(lines, file, create):
    checksum = sha256()
    count = 0
    with file.open("xb" if create else "rb") as h:
        for raw in lines:
            need(1000 < len(raw) < 65536 and raw.endswith(b"\n") and raw.count(b"\n") == 1)
            if create:
                need(h.write(raw) == len(raw))
            else:
                need(h.readline(65536) == raw, "Different numerical trace")
            count += 1
            checksum.update(raw)
        if create:
            h.flush()
            os.fsync(h.fileno())
        else:
            need(not h.read(1), "Unexpected prediction")
    need(count > 0)
    return dict(rows=count, decisions=count*153, sha=checksum.hexdigest())


def confirm(report, file):
    counter = sha256()
    rows = 0
    with file.open("rb") as source:
        while line := source.readline(65536):
            counter.update(line)
            rows += 1
            need(1000 < len(line) < 65536 and line.endswith(b"\n"))
    need(rows == report["rows"] and 153*rows == report["decisions"] and counter.hexdigest() == report["sha"])


def project(folder, output, seal, source, replay, save, forecast=None):
    need(__debug__)
    intake.protect(folder)
    intake.protect(output)
    need(source.resolve() == source and source.is_dir() and not source.is_symlink())
    need(len({folder, output, source}) == 3)
    for d in (folder, output, source):
        need(all(k not in d.parents for k in (folder, output, source)))
    repeat = forecast is not None
    if save:
        expected = {"predictions.local", "forecast.lock"} if repeat else set()
        need({item.name for item in output.iterdir()} == expected, "Preserve the previous run")
    guard(folder, output, source)
    fit, policy = data(folder, seal)
    rows, effects = policies.receipt(source, replay)
    program = {p: digest(content(HERE, p, 100000)) for p in ("policies.py", "mention_forecast.py")}
    check = {"method": program, "review": effects, "eligibility": seal,
             "counts": {k: len(policy[k]) for k in CORPORA}, "fit": asdict(policies.reference(fit))}
    if repeat:
        earlier = policies.document(output, "forecast.lock", forecast)
        need(encoded({k: earlier[k] for k in check}) == encoded(check))
    lines = serialize(fit, policy, rows, repeat)
    target = path(output, "predictions.local")
    proof = freeze(lines, target, save and not repeat)
    confirm(proof, target)
    need(proof["rows"] == sum(check["counts"].values()))
    record = encoded(dict(predictions=proof, **check))
    if repeat:
        need(record == encoded(earlier), "Different interpreter result")
        record = encoded(dict(matched=True, forecast=forecast, predictions=proof))
    name = "verified.lock" if repeat else "forecast.lock"
    if save:
        write(output, name, record)
    need(content(output, name, 512000) == record)
    return digest(record)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("seal")
    p.add_argument("source", type=Path)
    p.add_argument("replay")
    p.add_argument("--save", action="store_true")
    p.add_argument("--forecast")
    args = p.parse_args()
    print(project(**vars(args)))


if __name__ == "__main__":
    main()
