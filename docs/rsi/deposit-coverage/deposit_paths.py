"""Freeze all external forecasts as numerical digests. No article or outcome files are inputs here."""
import os
from pathlib import Path
import sys

from deposit_service import need, pack, put, sha
from access_schema import digest
from access_inputs import panel
import access_choices as original
import access_recompute as peer


def restricted(output):
    """After loading inputs, the decision process may open only its own receipt."""
    output = output.resolve()

    def hook(event, args):
        if event in ("subprocess.Popen", "socket.connect", "socket.getaddrinfo", "os.system", "os.exec",
                     "os.posix_spawn"):
            raise PermissionError("no external step")
        if event != "open":
            return
        name = args[0]
        if isinstance(name, (str, bytes, os.PathLike)):
            p = Path(os.path.abspath(os.fsdecode(name)))
            if p == output and p.resolve() == p:
                return
        raise PermissionError("closed decision inputs")

    return hook


def receipt(facts, index):
    raw = pack(facts)
    need(index == facts["index"] and len(facts["results"]) == 180)
    return dict(index=index, numerical=sha(raw), bytes=len(raw), rows=180)


def checked(seals, size):
    need(type(seals) is list and len(seals) == size > 0)
    for i, entry in enumerate(seals):
        need(entry == dict(index=i, rows=180, bytes=entry["bytes"], numerical=digest(entry["numerical"])))
        need(type(entry["bytes"]) is int and 0 < entry["bytes"] < 4_000_000)
    return dict(positions=size, records=size*180, numerical=sha(pack(seals)))


def compute(records, fit, rows, *, independent=False, echo=False):
    if independent:
        rules = peer.programs(rows)
    else:
        rules = original.library(rows)
    need(len(rules) == 36)
    for i, group in enumerate(records):
        x, known = panel(group)
        if independent:
            data = peer.reconstruct(fit.describe(), group["x"], group["known"], i, rules)
        else:
            data = original.journal(fit, x, known, i, rules)
        if echo and (i+1) % 16 == 0:
            print("reconstructed" if independent else "sealed", i+1, flush=True)
        yield data


def run(independent, path, key, groups, fit, rows, sealed, create):
    need(independent is (sealed is not None) and path.resolve() == path)
    sys.addaudithook(restricted(path))
    choices = compute(groups, fit, rows, independent=independent, echo=True)
    orders = [receipt(x, i) for i, x in enumerate(choices)]
    summary = checked(orders, len(groups))
    if independent:
        need(sealed["records"] == orders and sealed["summary"] == summary, "different forecast or decision")
        note = dict(choices=key, summary=summary)
    else:
        note = dict(observed=key, summary=summary, records=orders)
    return put(path, pack(note), create)


def confirmed(source, reference, rows, seals):
    choices = compute(source, reference, rows)
    for i, (row, facts, result) in enumerate(zip(source, choices, seals, strict=True)):
        need(receipt(facts, i) == result)
        yield row, facts
