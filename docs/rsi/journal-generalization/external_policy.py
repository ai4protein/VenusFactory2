"""Four generations of frozen offers. Both decision programs see only the numerical packet."""

import external_protocol as p

# isort: split
# The preceding module registers the frozen evaluators before import.
import eval_paths
from eval_alt_paths import verify_block
from eval_alt_policy import Reference
from eval_alt_ranks import identical
from external_protocol import inputs as ei
from external_protocol import need, pack

DRAFTS = p.old.ORIGIN / "transfer_drafts.json"
DRAFT_PIN = "47c2800a470c58dba57626cdceee32b4444bb6f5063a4dd55ea0fca2df2b10bb"


def histories(rows):
    """Authenticate every step and the carry rule without requesting a fifth delivery."""
    order = (slot for batch in ei.study.design.schedule(ei.study.FIRST) for slot in batch)
    history = {(b, arm): [] for b in ei.BLOCKS for arm in ei.ARMS}
    plans = {k: [] for k in history}
    current = dict.fromkeys(history, ei.trial.INITIAL)
    for slot, item in zip(order, rows, strict=True):
        b, arm, g = slot
        key = b, arm
        need(slot == (item["block"], item["arm"], item["generation"]))
        need(item["case"] == ei.study.design.case(ei.study.FIRST, *slot))
        need(len(history[key]) + 1 == g)
        proposal = item["proposal"]
        program = ei.study.writers.program(proposal)
        need(item["status"] in ei.study.writers.STATUS)
        need((program is not None) == (item["status"] == "valid"))
        installed = program or current[key]
        need(pack(installed.export()) == pack(item["draft"]))
        changes = [k for k in ei.study.LEVERS if installed.export()[k] != current[key].export()[k]]
        need(item["changed"] == changes)
        aim, lever = (proposal["aim"], proposal["lever"]) if proposal else (None, None)
        history[key].append((program, aim, lever))
        plans[key].append(proposal)
        current[key] = installed
    need(len(history) == 24 and all(len(v) == 4 for v in history.values()))
    authors = {key: ei.Author(*map(tuple, zip(*steps, strict=True))) for key, steps in history.items()}
    return authors, plans


def load():
    return histories(p.old.locked(DRAFTS, DRAFT_PIN)["logs"])


def inspect_packet(packet, method):
    return ei.decode(packet, method, 4, p.BATCHES, p.TARGETS)


def raw_options(packet, authors, method):
    evidence = inspect_packet(packet, method)
    for name, values in eval_paths.generate(evidence, authors):
        need(name in p.archive.CHOICES)
        yield name, p.archive.payload(name, values)


def primary(packet, authors, method, persist=False):
    digests = {}
    for name, data in raw_options(packet, authors, method):
        need(name not in digests)
        if persist:
            p.store(p.HOME / name, data)
        digests[name] = p.digest(data)
        if name.startswith("ratings_"):
            print("decisions", name, flush=True)
    need(tuple(digests) == p.archive.CHOICES)
    return digests


def read_choice(name):
    need(name in p.archive.CHOICES)
    return p.read(p.HOME / name)


def independent(packet, plans, read, method):
    """Rebuild each comparison using the separate interpreter and path simulator."""
    inspect_packet(packet, method)
    ref = Reference(packet, p.BATCHES, p.TARGETS)
    identical(read("menus.jsonl"), [ref.menus[j] for j in p.TARGETS], "all menus")
    omission = read("omissions.json")
    log = {(r["block"], r["arm"]): r["drops"] for r in omission}
    need(len(omission) == len(log) == 24 and set(log) == set(plans))
    for b in ei.BLOCKS:
        offers = {a: plans[b, a] for a in ei.ARMS}
        choices = read(f"choices_{b}.jsonl")
        ratings = read(f"ratings_{b}.jsonl")
        verify_block(ref, b, offers, choices, ratings, log)
        print("independently rebuilt", b, flush=True)
    ref.memo.cache_clear()
    identical(
        read("authority.json"),
        {"scope": 4, "blocks": 8, "components": len(p.TARGETS), "fifth": None},
        "no fifth revision",
    )
