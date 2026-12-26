"""Independent prompt, reassignment, collection and accounting checks.

The sole source material read here is the instruction literal. The caller
supplies all evidence and receipts. No model or collection module is imported.
"""
import ast
from collections import Counter
from datetime import datetime, timedelta
from fractions import Fraction
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path

from .check_sibling import act


_ARMS = ("true", "sham", "local")
_ARCHIVE = (2, 3, 4, 2, 3)
_POOLED = {"trial": [20, 1, 0, 0, 0, 0], "keep": [20, 1, 1, 0, 0, 0, 0]}
_TOKENS = ("input_tokens", "output_tokens", "total_tokens", "cached_input_tokens",
           "reasoning_output_tokens")
_META = ("version", "actual_model", "seconds", "cost_usd", "reconnections",
         "https_retry", "exit")
_MOVES = ("moved", "changed", "sum_changed", "sign_changed", "cross_bin",
          "error_changed", "visible_cells")


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _instruction():
    source = Path(__file__).with_name("sibling_prompt.py").read_text(encoding="utf-8")
    values = [node.value for node in ast.parse(source).body if isinstance(node, ast.Assign)
              and any(isinstance(t, ast.Name) and t.id == "INSTRUCTION" for t in node.targets)]
    _require(len(values) == 1, "instruction count")
    value = ast.literal_eval(values[0])
    _require(type(value) is str and value, "instruction literal")
    return value


def _hash(text):
    return sha256(text.encode("utf-8")).hexdigest()


def _distinct(pairs):
    fields = dict(pairs)
    _require(len(fields) == len(pairs), "duplicate response field")
    return fields


def _decode(raw):
    try:
        doc = json.loads(raw, object_pairs_hook=_distinct)
        if (type(doc) is not dict or
                set(doc) != {"hypothesis", "rationale", "falsifier", "program"} or
                any(type(v) is not str or not v.strip() for v in doc.values())):
            return None
        rule = json.loads(doc["program"], object_pairs_hook=_distinct)
        act(rule, [0]*7)
        return rule
    except (ValueError, TypeError, RecursionError):
        return None


def _receipt(row, slot, prompt, usage):
    _require(row["id"] == slot and row["prompt"] == prompt and
             row["prompt_sha256"] == _hash(prompt), slot+" prompt")
    _require(row["requested"] == "gpt-6.3-astra" and row["effort"] == "ultra",
             slot+" request profile")
    raw, error = row.get("raw"), row.get("error")
    _require(error is None or (type(error) is str and error), slot+" failure flag")
    if type(raw) is str:
        _require(row["answer_sha256"] == _hash(raw), slot+" answer hash")
        _require((len(raw) > 8000) == (error == "oversize_response"), slot+" size")
    else:
        _require(raw is None and error and error != "oversize_response" and
                 row.get("answer_sha256") is None, slot+" missing response")
    program = None
    if error is None:
        _require(type(row["exit"]) is int and row["exit"] == 0, slot+" exit code")
        program = _decode(raw)
        if program is None:
            error = "invalid_program"
    expected = {key: row.get(key) for key in _TOKENS + _META}
    expected["error"] = error
    _require(type(usage) is dict and usage == expected and
             all(type(usage[k]) is type(v) for k, v in expected.items()), slot+" usage")
    i, o, total, cached, reasoning = [row.get(k) for k in _TOKENS]
    _require(all(v is None or type(v) is int and v >= 0
                 for v in (i, o, total, cached, reasoning)), slot+" token counter")
    _require(total == (None if i is None or o is None else i+o) and
             (cached is None or i is None or cached <= i) and
             (reasoning is None or o is None or reasoning <= o), slot+" token accounting")
    return program, error


def _bin(row):
    return (4*int(row[0] > 0) + 2*int(row[1]+row[2] > 0) + int(row[3]+row[4] > 0))


def _review(rule, row):
    h, x, y, u, v, _, _ = row
    a, b = 20*(x+y), 20*(u+v)
    features = (h, a, b, h if h*(a+b) < 0 else 0, a if x*y > 0 else 0,
                b if u*v > 0 else 0, a+b if a*b > 0 else 0)
    return sum(i*j for i, j in zip(rule["keep"], features, strict=True)) > 0


def _format(totals):
    lines = []
    for i, (n, wrong, b, c, gain) in enumerate(totals):
        label = "RWA"[i//8]
        means = [round(Fraction(x, n*7200)) if n else 0 for x in (b, c, gain)]
        lines.append(" ".join([f"{label}{i%8:03b}", f"{n:03d}", f"{wrong:03d}"] +
                              [f"{m:+06d}" for m in means]))
    return lines


def _feedback(rule, batches, missing, seed, path, generation, shuffle):
    """Produce both the displayed table and counts invisible to the model."""
    if hasattr(batches, "tolist"):
        batches = batches.tolist()
    _require(len(batches) == 8 and all(len(batch) == 48 for batch in batches),
             "eight packets of 48")
    counts = dict.fromkeys(_MOVES, 0)
    facts = [[0]*5 for _ in range(24)]
    shown = [[0]*5 for _ in range(24)]
    for j, batch in enumerate(batches):
        members = [[], [], []]
        for i, row in enumerate(batch):
            code = act(rule, row)
            if missing[i]:
                _require(not any(row), "failed archive signal")
            else:
                members[code].append(i)
        for code, group in enumerate(members):
            if shuffle and len(group) > 1:
                group.sort(key=lambda i: _hash(
                    f"sibling|{seed}|{path}|{generation}|{j}|{code}|{i}"))
            for pos, i in enumerate(group):
                source = group[(pos+1) % len(group)] if shuffle else i
                row, donor = batch[i], batch[source]
                u, v = sum(row[5:]), sum(donor[5:])
                counts["moved"] += source != i
                counts["changed"] += tuple(row[5:]) != tuple(donor[5:])
                counts["sum_changed"] += u != v
                counts["sign_changed"] += (u > 0)-(u < 0) != (v > 0)-(v < 0)
                counts["cross_bin"] += _bin(row) != _bin(donor)
                counts["error_changed"] += ((u < 0) != (v < 0) if code == 2
                                            else (u > 0) != (v > 0))
                b = row[3]+row[4]
                k = code*8 + _bin(row)
                for out, c in ((facts[k], u), (shown[k], v)):
                    out[0] += 1
                    out[1] += c < 0 if code == 2 else c > 0
                    out[2] += b
                    out[3] += c
                    out[4] += (b + (c if _review(rule, row) else 0) if code == 0
                               else c if code == 1 else -c)
    # Counts, terminal errors, B and C sums are preserved within each action.
    for start in range(0, 24, 8):
        for item in range(4):
            _require(sum(x[item] for x in facts[start:start+8]) ==
                     sum(x[item] for x in shown[start:start+8]), "marginal mismatch")
    output = _format(shown)
    counts["visible_cells"] = sum(a != b for a, b in zip(output, _format(facts), strict=True))
    return "\n".join(output), counts


def _times(orders, receipts):
    """Check wave barriers, never impose a start ordering within a wave."""
    uncertain = []
    starts, ends = {}, {}
    for slot in sorted(receipts):
        row = receipts[slot]
        for field, store in (("started", starts), ("finished", ends)):
            try:
                stamp = datetime.fromisoformat(row[field])
                if stamp.utcoffset() != timedelta(0):
                    raise ValueError("not UTC")
                store[slot] = stamp
            except (KeyError, TypeError, ValueError):
                uncertain.append(dict(kind="unusable_utc", slot=slot, field=field))
        duration = row.get("seconds")
        _require(type(duration) in (int, float) and isfinite(duration) and duration >= 0,
                 slot+" monotonic duration")
        if slot in starts and slot in ends:
            observed = (ends[slot]-starts[slot]).total_seconds()
            if observed < 0 or abs(observed-duration) > 1.0:
                uncertain.append(dict(kind="clock_difference", slot=slot, wall=observed,
                                      elapsed=duration))

    def barrier(prior, later, kind):
        before = [s for s in prior if s in ends]
        after = [s for s in later if s in starts]
        if before and after:
            a, b = max(before, key=ends.get), min(after, key=starts.get)
            if ends[a] > starts[b]:
                uncertain.append(dict(kind=kind, prior=a, later=b,
                                      seconds=(ends[a]-starts[b]).total_seconds()))

    nwaves = []
    for i, order in enumerate(orders):
        waves = [order[j:j+6] for j in range(0, len(order), 6)]
        nwaves.append(len(waves))
        if i:
            barrier(orders[i-1], order, "generation_overlap")
        for previous, current in zip(waves, waves[1:]):
            barrier(previous, current, "wave_overlap")
    return dict(waves=nwaves, generation_barriers=len(orders)-1,
                wave_barriers=sum(nwaves)-len(orders),
                consistent=not uncertain, uncertain=uncertain)


def _cost(usages):
    return dict(slots=len(usages), failed=sum(r["error"] is not None for r in usages),
                seconds=round(sum(r["seconds"] for r in usages), 3),
                known={k: sum(r[k] for r in usages if r[k] is not None) for k in _TOKENS},
                missing={k: sum(r[k] is None for r in usages) for k in _TOKENS})


def verify(ledger, development, failures, seed, receipts):
    """Check the physical assignment and reconstructed prompts for 180 slots.

    Arrays are ordered G1 to G5. Counts of changed observations refer to
    logical requests. Only the physical accounting represents actual requests.
    Clock inconsistencies are reported separately from structural mismatches.
    """
    _require(type(seed) is str and len(seed) == 64 and bytes.fromhex(seed).hex() == seed,
             "seed format")
    prompt_head = _instruction()
    histories, usage = ledger["histories"], ledger["usage"]
    paths = range(1, 13)
    calls = [(p, a) for p in paths for a in _ARMS]
    _require(set(histories) == {f"{p}-{a}" for p, a in calls} and
             all(len(history) == 5 for history in histories.values()), "history coverage")
    _require(set(development) == set(paths) and all(len(v) == 5 for v in development.values()),
             "development shape")
    masks = {}
    for source in sorted(set(_ARCHIVE)):
        mask = failures(source)
        if hasattr(mask, "tolist"):
            mask = mask.tolist()
        _require(len(mask) == 48 and all(type(x) is bool for x in mask), "failed offers")
        masks[source] = mask

    order, logical, generations = [], [], []
    exposed = set()
    for g in range(1, 6):
        slots, decoded, texts = {}, {}, {}
        moves = {arm: Counter(dict.fromkeys(_MOVES, 0)) for arm in _ARMS}
        valid = dict.fromkeys(_ARMS, 0)
        changed_paths = dict.fromkeys(_ARMS, 0)
        for p, arm in sorted(calls, key=lambda x: _hash(f"call|{seed}|{g}|{x[0]}|{x[1]}")):
            here = f"{p}-{arm}"
            event = histories[here][g-1]
            source = f"{p}-true" if arm == "local" else here
            parent = histories[source][g-2]["retained"] if g > 1 else _POOLED
            act(parent, [0]*7)
            detail, counts = "", dict.fromkeys(_MOVES, 0)
            if g > 1:
                detail, counts = _feedback(parent, development[p][g-2], masks[_ARCHIVE[g-2]],
                                           seed, p, g, arm != "true")
            header = json.dumps({"current": parent, "generation": g, "path": p},
                                sort_keys=True, separators=(",", ":"))
            text = prompt_head + header + "\n" + detail
            texts[p, arm] = text
            if text not in slots:
                slot = slots[text] = f"g{g}-p{p:02}-{arm}"
                _require(slot in receipts and slot in usage, "missing "+slot)
                decoded[slot] = _receipt(receipts[slot], slot, text, usage[slot])
            slot = slots[text]
            proposal, error = decoded[slot]
            _require(event["slot"] == slot and event["parent"] == parent and
                     event["binding"] == {k: counts[k] for k in ("moved", "changed")},
                     f"{here} G{g} assignment")
            _require(event["proposal"] == proposal and event["error"] == error,
                     f"{here} G{g} delivery")
            if proposal is None:
                _require(event["action"] == "failed", slot+" failed state")
            elif g == 1:
                _require(event["action"] == "initial", slot+" first state")
            else:
                _require(event["action"] in ("R", "W", "A"), slot+" action")
            expected = proposal if event["action"] in ("initial", "A") else parent
            _require(event["retained"] == expected, slot+" inherited state")
            logical.append(usage[slot])
            valid[arm] += proposal is not None
            moves[arm].update(counts)
            changed_paths[arm] += counts["visible_cells"] > 0
        ids = list(slots.values())
        order.append(ids)
        different = sum(texts[p, "true"] != texts[p, "local"] for p in paths)
        _require(different == changed_paths["local"], "unexplained sibling difference")
        forks = []
        for p in paths:
            t, s = (histories[f"{p}-{arm}"][g-1] for arm in ("true", "sham"))
            if (t["parent"] != s["parent"] and texts[p, "true"] != texts[p, "sham"]
                    and None not in (t["proposal"], s["proposal"])
                    and t["proposal"] != s["proposal"]):
                forks.append(p)
                exposed.add(p)
        generations.append(dict(generation=g, valid=valid, true_local_different=different,
                                moves=moves, prompts_changed_by_shuffle=changed_paths,
                                distinct_descendants=forks,
                                physical=_cost([usage[k] for k in ids])))
    physical = [slot for group in order for slot in group]
    _require(order == ledger["order"], "physical request order")
    _require(len(physical) == len(set(physical)) and
             set(physical) == set(receipts) == set(usage), "physical receipt coverage")
    timing = _times(order, receipts)
    return dict(bindings_verified=True, physical=_cost([usage[k] for k in physical]),
                logical=_cost(logical), reused=len(logical)-len(physical),
                generations=generations, exposed_paths=sorted(exposed), timing=timing,
                exposure_checks=dict(valid=all(min(x["valid"].values()) >= 10 for x in generations),
                                     final_prompts=generations[-1]["true_local_different"] >= 10,
                                     descendants=len(exposed) >= 8))
