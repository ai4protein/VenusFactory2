"""Read-only receipt and installation audit for a closed development run.

Share only the archived bank and the arithmetic expression interpreter. Rebuild
the prompt batches and all four-period decisions before comparing the ledger.
A local seal checks consistency, not the backend identity or external timestamp.
"""
from collections import Counter, defaultdict
from datetime import datetime
from fractions import Fraction
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path

import numpy as np

import bank
from bank import ac


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MAIN = ("inherit", "sham", "restart")
EXTRA = {"repeat": "inherit", "resetdraw": "restart"}
PROFILE = dict(requested="gpt-6.3-astra", effort="ultra", generations=5, paths=4,
               workers=4, timeout=360, limit=8000, arms=[*MAIN, *EXTRA])
TOKENS = ("input_tokens", "output_tokens", "total_tokens",
          "cached_input_tokens", "reasoning_output_tokens")
METADATA = ("cost_usd", "seconds", "reconnections", "https_retry", "version",
            "actual_model", "exit", "exception_type")
SOURCES = {
    "docs/rsi/action-credit": "PROTOCOL.md DESIGN.md instruction.txt pilot.py bank.py "
                              "instrument.py audit_cost.py evaluation.py",
    "docs/rsi": "opportunity-pilot/opportunities.py reset-study/precision.py "
                "venue-editor/evolution.py salience-study/support.py",
    "scripts/evidence_lab": "run_feedback.py",
    "src/agent/scientist/evidence_lab": "action_credit.py matched_votes.py notebook.py "
                                        "prompts.py revision_rule.py salience.py screening.py",
    "src/agent/scientist/literature_fallback": "accounting.py desktop.py",
}


def require(valid, where):
    if not valid:
        raise ValueError("Installation audit failed at " + where)


def canonical(item):
    return json.dumps(item, sort_keys=True, separators=(",", ":"), allow_nan=False)


def unique(items):
    result = dict(items)
    require(len(result) == len(items), "duplicate JSON key")
    return result


def parse(raw):
    value = json.loads(raw, object_pairs_hook=unique)
    canonical(value)  # Also reject nonfinite values.
    return value


def read(path):
    require(path.is_file() and not path.is_symlink(), path.name)
    return path.read_bytes().replace(b"\r\n", b"\n")


def slots(g):
    names = ["common"] if g == 1 else list(MAIN)
    if g == 5:
        names.extend(EXTRA)
    return {f"g{g}-p{i}-{a}" for i in range(4) for a in names}


def archive(base):
    """Require an exact, complete receipt set before inspecting its contents."""
    seal = parse(read(base/"sealed.json"))
    calls = base/"calls"
    names = {s+".json" for g in range(1, 6) for s in slots(g)}
    require(calls.is_dir() and not calls.is_symlink()
            and {p.name for p in calls.iterdir()} == names, "receipt inventory")
    paths = {"registration.json", "ledger.json"} | {"calls/"+name for name in names}
    require(set(seal) == paths, "seal inventory")
    data = {}
    for rel in sorted(paths):
        raw = read(base/rel)
        require(sha256(raw).hexdigest() == seal[rel], rel)
        data[rel] = parse(raw)
    plan = data["registration.json"]
    require(plan["profile"] == PROFILE and len(plan["seed"]) == 64
            and bytes.fromhex(plan["seed"]).hex() == plan["seed"], "profile or seed")
    sources = {f"{folder}/{name}" for folder, files in SOURCES.items() for name in files.split()}
    require(set(plan["sources"]) == sources, "registered source list")
    for rel in sources:
        require(sha256(read(ROOT/rel)).hexdigest() == plan["sources"][rel], rel)
    return plan, data["ledger.json"], {Path(k).stem: data["calls/"+k] for k in names}


def decode(slot, row):
    require(row["id"] == slot and row["requested"] == PROFILE["requested"]
            and row["effort"] == "ultra" and not row.get("model_unavailable")
            and row["actual_model"] in (None, PROFILE["requested"]), slot+" profile")
    require(row["prompt_sha256"] == sha256(row["prompt"].encode()).hexdigest(), slot+" prompt")
    info = {k: row.get(k) for k in TOKENS + METADATA}
    i, o, total, cached, reasoning = (info[k] for k in TOKENS)
    require(all(info[k] is None or type(info[k]) is int and 0 <= info[k] < 2**63
                for k in TOKENS + ("reconnections",)), slot+" counters")
    require(total == (i+o if i is not None and o is not None else None)
            and (cached is None or i is None or cached <= i)
            and (reasoning is None or o is None or reasoning <= o), slot+" accounting")
    for k in ("seconds", "cost_usd"):
        x = info[k]
        require(k == "cost_usd" and x is None or type(x) in (float, int) and isfinite(x)
                and x >= 0, slot+" "+k)
    require(info["https_retry"] is None or type(info["https_retry"]) is bool, slot+" transport")
    error, raw, formula = row.get("error"), row.get("raw"), None
    if isinstance(raw, str):
        require(row["answer_sha256"] == sha256(raw.encode()).hexdigest(), slot+" answer")
    else:
        require("answer_sha256" not in row, slot+" missing answer")
    require((error == "oversize_response") == (isinstance(raw, str) and len(raw) > 8000),
            slot+" length")
    if error is not None:
        require(error in {"timeout", "transport_exception", "empty_response", "invalid_event",
                          "invalid_completion", "unexpected_tool", "unexpected_message",
                          "turn_failed", "cli_failed", "oversize_response"}, slot+" failure")
        if error == "timeout":
            require(raw is None and "exit" not in row, slot+" timeout")
        if error == "transport_exception":
            require(bool(info["exception_type"]), slot+" exception")
        if error == "empty_response":
            require(not isinstance(raw, str), slot+" empty")
        if error == "cli_failed":
            require(info["exit"] != 0 or raw is None or total is None, slot+" CLI status")
    else:
        require(type(info["exit"]) is int and info["exit"] == 0
                and isinstance(raw, str), slot+" unexpected failure")
        try:
            proposal = parse(raw)
            if (type(proposal) is not dict
                    or set(proposal) != {"program", "hypothesis", "falsifier", "rationale"}
                    or not all(isinstance(v, str) and v.strip() for v in proposal.values())):
                raise ValueError("Incomplete proposal")
            formula = canonical(ac.parse(proposal["program"]))
        except (ValueError, TypeError, RecursionError):
            error = "invalid_formula"
    return formula, dict(info, error=error)


def usage(rows):
    result = {}
    for k in TOKENS + ("cost_usd",):
        known = [r[k] for r in rows if r[k] is not None]
        result[k] = dict(known=sum(known), unknown=len(rows)-len(known))
    result.update(requests=len(rows), errors=dict(Counter(r["error"] for r in rows if r["error"])),
                  reported_models=sum(r["actual_model"] is not None for r in rows),
                  https=sum(r["https_retry"] is True for r in rows),
                  reconnections=sum(r["reconnections"] or 0 for r in rows))
    return result


def reference(offer):
    a = sum(offer.a)
    return "R" if a <= 0 else "A" if a+sum(offer.b) > 0 else "W"


def observations(data, group):
    """Construct prompt cells from integer payoffs, rotating only the sham C pairs."""
    pools = defaultdict(list)
    for x in data.offers:
        require(x.key == f"{group}/{x.proposal}", "prompt group")
        pools[x.source, reference(x)].append(x.key)
    donors = dict(data.outcomes)
    if group:
        for keys in pools.values():
            order = sorted(keys, key=lambda k: sha256(("action-credit-v1/"+k).encode()).digest())
            for i, key in enumerate(order):
                donors[order[i-1]] = data.outcomes[key]

    def table(outcomes):
        cells = defaultdict(list)
        for x in data.offers:
            tag = reference(x)
            a, b, c = sum(x.a), sum(x.b), sum(outcomes[x.key])
            key = (tag, int(x.a[0]*x.a[1] > 0), int(b > 0), int(x.b[0]*x.b[1] > 0))
            best = max(0, b, b+c)
            gate = best if tag == "R" else best-max(b, b+c)
            keep = {"R": 0, "A": max(-c, 0), "W": max(c, 0)}[tag]
            cells[key].append((a, b, c, b+c if a+b > 0 else b, gate, keep,
                               max(-c if tag == "A" else c, 0)))
        out = []
        for key, values in sorted(cells.items()):
            # Preserve the historical order of floating point operations and signed zeros.
            means = [float(np.round(sum(col)/len(values)/200000., 4)) for col in zip(*values)]
            out.append([*key, len(values), *means])
        return out

    return table(data.outcomes), table(donors), sum(donors[k] != v for k, v in data.outcomes.items())


def four_periods(batch, generation):
    fit = batch(0, [generation+4])
    history = tuple(ac.r.Feedback(x, reference(x), fit.outcomes[x.key]) for x in fit.offers)
    periods = [batch(1, [i]) for i in range(6+4*generation, 10+4*generation)]
    cache = {}

    def score(formula):
        if formula not in cache:
            update = ac.Update("original", formula, history)
            totals = []
            for data in periods:
                earned = Counter()
                counts = Counter(x.source for x in data.offers)
                require(len(counts) == 3, "installation source groups")
                actions = ac.votes(update, data.offers)
                for x, vote in zip(data.offers, actions, strict=True):
                    b, c = sum(x.b), sum(data.outcomes[x.key])
                    earned[x.source] += {"R": 0, "W": b, "A": b+c}[vote]
                totals.append(sum(Fraction(earned[s], n) for s, n in counts.items())/1_200_000)
            cache[formula] = totals
        return cache[formula]

    return score


def decide(delta):
    a, b, c, d = delta
    vote = "R"
    if a+b > 0:
        vote = "A" if a+b+c > 0 else "W"
    options = {"R": Fraction(0), "W": c/2, "A": (c+d)/2}
    realized = options[vote]
    return vote, dict(periods=[str(x) for x in delta], realized=str(realized),
                      regret=str(max(options.values())-realized),
                      terminal_wrong=(d < 0 if vote == "A" else d > 0))

def audit(base=HERE):
    plan, ledger, records = archive(Path(base))
    return reconstruct(plan, ledger, records, *bank.load())


def reconstruct(plan, ledger, records, batch, development, *, projected=False):
    require(canonical(development) == canonical(plan["development"]), "development provenance")
    require(set(ledger) == {"lines", "usage", "changes", "orders"}, "ledger schema")
    arms = [*MAIN, *EXTRA]
    keys = {f"{i}-{a}" for i in range(4) for a in arms}
    require(set(ledger["lines"]) == keys and len(ledger["orders"]) == len(ledger["changes"]) == 5,
            "ledger allocation")
    for key in keys:
        require(len(ledger["lines"][key]) == (1 if key.split("-")[1] in EXTRA else 5), key)
    initial = canonical(ac.parse(ac.SIGNED))
    current = dict.fromkeys(keys, initial)
    head = (HERE/"instruction.txt").read_text(encoding="utf-8")
    attributed = {arm: [] for arm in arms}
    votes = {arm: Counter() for arm in MAIN}
    timings = datetime.fromisoformat(plan["time"])
    usage_map, proposals = {}, {}
    ordinary, rotated = [], []
    for g in range(1, 6):
        order = sorted(slots(g), key=lambda k: sha256((plan["seed"]+k).encode()).hexdigest())
        require(ledger["orders"][g-1] == order, "request order")
        for i in range(0, len(order), 4):
            wave = order[i:i+4]
            finished = []
            for slot in wave:
                raw = records[slot]
                start, end = (datetime.fromisoformat(raw[n]) for n in ("started", "finished"))
                require(timings <= start <= end, slot+" wave timing")
                finished.append(end)
                if projected:
                    proposals[slot], usage_map[slot] = raw["formula"], raw["usage"]
                else:
                    proposals[slot], usage_map[slot] = decode(slot, raw)
            timings = max(finished)

        linked, sham, moved = observations(batch(0, [g-1]), g-1)
        ordinary.append(linked)
        rotated.append(sham)
        equal = []
        score = four_periods(batch, g)
        before = current.copy()
        for i in range(4):
            prompts = {}
            for arm in (arms if g == 5 else MAIN):
                source = EXTRA.get(arm, arm)
                parent = initial if source == "restart" else before[f"{i}-{source}"]
                slot = f"g{g}-p{i}-" + ("common" if g == 1 else arm)
                notes = rotated if source == "sham" else ordinary
                prompt = f"{head}\nPrior updater\n{parent}\nReference batches\n{canonical(notes)}"
                if projected:
                    require(records[slot]["prompt_digest"] == sha256(prompt.encode()).hexdigest(),
                            slot+" reconstructed input hash")
                else:
                    require(records[slot]["prompt"] == prompt, slot+" reconstructed prompt")
                prompts[arm] = prompt
                attributed[arm].append(usage_map[slot])
                submitted = proposals[slot]
                key = f"{i}-{arm}"
                vote, details = None, None
                if arm in EXTRA:
                    require(prompt == prompts[source], slot+" redraw")
                elif submitted is not None:
                    delta = [x-y for x, y in zip(score(submitted), score(parent), strict=True)]
                    vote, details = decide(delta)
                if arm in MAIN:
                    votes[arm][vote or "failed"] += 1
                current[key] = submitted if vote == "A" else parent
                expected = dict(slot=slot, generation=g, parent=parent, submitted=submitted,
                                installed=current[key], vote=vote, audit=details)
                actual = ledger["lines"][key][0 if arm in EXTRA else g-1]
                require(canonical(actual) == canonical(expected), key+f" generation {g}")
            equal.append(prompts["inherit"] == prompts["sham"])
        changes = dict(moved=moved, summary_changed=linked != sham, identical_prompt=equal)
        require(canonical(changes) == canonical(ledger["changes"][g-1]), f"G{g} reassignment")
    require(canonical(ledger["usage"]) == canonical(usage_map), "ledger usage")
    require(set(records) == set(usage_map) and len(usage_map) == 60
            and sum(map(len, attributed.values())) == 68, "request budget")
    return dict(physical=usage([usage_map[k] for k in sorted(usage_map)]),
                attributed={a: usage(rows) for a, rows in attributed.items()},
                votes=votes, logical_slots=68, redraw_slots=8)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?", default=HERE)
    print(json.dumps(audit(parser.parse_args().directory), sort_keys=True, indent=2))
