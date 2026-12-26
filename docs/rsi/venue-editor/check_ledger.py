"""Read-only audit of sealed requests, not a scoring or prompt-table replay.

Physical usage counts receipts once. Logical usage repeats any shared receipt
for each exposed arm. A separate slot documents a separate request, not an
independent stochastic draw or confirmation of the backend model.
"""
from collections import Counter
from datetime import datetime, timedelta
from hashlib import sha256
import json
import math
from pathlib import Path
import re


ARMS = ("real", "rotated", "same", "repeat", "masked", "hidden", "fixed")
SOURCE = {a: a if a in ("rotated", "masked", "fixed") else "real" for a in ARMS}
PROFILE = dict(model="gpt-6.3-astra", effort="ultra", seconds=360, maximum_chars=8000,
               workers=6, paths=12, generations=5, arms=list(ARMS))
DEFAULT = dict(edit=["mul", 0.25, "d"], trial="a", keep=["add", "a", "b"])
TOKENS = ("input_tokens", "output_tokens", "total_tokens",
          "cached_input_tokens", "reasoning_output_tokens")
DETAIL = TOKENS + ("version", "actual_model", "seconds", "cost_usd", "reconnections",
                   "https_retry", "exit")
ERRORS = {"invalid_event", "invalid_completion", "turn_failed", "unexpected_tool",
          "unexpected_message", "cli_failed", "desktop_unavailable", "timeout",
          "empty_response", "oversize_response", "transport_exception"}
INSTRUCTION = "docs/rsi/venue-editor/instruction.txt"
SOURCES = {
    "scripts/evidence_lab/run_feedback.py",
    "src/agent/scientist/literature_fallback/desktop.py",
    "src/agent/scientist/literature_fallback/accounting.py",
    "src/agent/scientist/evidence_lab/salience.py",
    "src/agent/scientist/evidence_lab/screening.py",
    *("docs/rsi/salience-study/" + name for name in ("parents.py", "support.py", "check_support.py")),
    *("docs/rsi/venue-editor/" + name for name in (
        "instruction.txt", "run_editor.py", "evolution.py", "PROTOCOL.md", "DESIGN.md",
        "development.json", "support.json", "roster.json", "routing.json")),
}


def _need(ok, reason):
    if not ok:
        raise ValueError(reason)


def _unique(pairs):
    obj = dict(pairs)
    _need(len(obj) == len(pairs), "repeated JSON key")
    return obj


def _wire(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _sha(text):
    return sha256(text.encode("utf8")).hexdigest()


def _timestamp(value):
    date = datetime.fromisoformat(value)
    _need(date.utcoffset() == timedelta(0), "expected UTC timestamp")
    return date


def _load(path, expected=None):
    _need(path.is_file() and not path.is_symlink(), "missing or indirect input")
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    digest = sha256(raw).hexdigest()
    _need(expected is None or digest == expected, "file differs from seal: " + path.name)
    return json.loads(raw, object_pairs_hook=_unique), digest


def _records(root):
    folder = root / "calls"
    _need(folder.is_dir() and not folder.is_symlink(), "missing or indirect receipts")
    paths = sorted(folder.iterdir())
    _need(all(p.suffix == ".json" and p.is_file() and not p.is_symlink() for p in paths),
          "non-receipt or interrupted slot")
    seal, digest = _load(root / "sealed.json")
    names = {"calls/" + p.name for p in paths} | {"ledger.json", "registration.json"}
    _need(set(seal) == names and all(re.fullmatch("[a-f0-9]{64}", v) for v in seal.values()),
          "incomplete or extra sealed files")
    plan, _ = _load(root / "registration.json", seal["registration.json"])
    book, _ = _load(root / "ledger.json", seal["ledger.json"])
    calls = {p.stem: _load(p, seal["calls/" + p.name])[0] for p in paths}
    _need(_wire(plan["profile"]) == _wire(PROFILE)
          and re.fullmatch("[a-f0-9]{64}", plan["seed"]), "registration profile")
    # Source data and scoring code are deliberately outside this audit.
    sources = plan["sources"]
    _need(SOURCES <= set(sources) and all(re.fullmatch("[a-f0-9]{64}", v)
                                           for v in sources.values()), "source digests")
    _need(set(book["usage"]) == set(calls) and len(book["order"]) == PROFILE["generations"],
          "incomplete usage or generations")
    return plan, book, calls, digest


def _child(raw):
    """Check response schema and structural limits only. Never evaluate expressions."""
    try:
        msg = json.loads(raw, object_pairs_hook=_unique)
        if (type(msg) is not dict or set(msg) != {"program", "hypothesis", "rationale", "falsifier"}
                or not all(type(v) is str and v.strip() for v in msg.values())):
            return None
        program = json.loads(msg["program"], object_pairs_hook=_unique)
        fields = {"edit": set("dmnNuvk"), "trial": set("as"), "keep": set("asbt")}
        if type(program) is not dict or set(program) != set(fields):
            return None
        arities = {"neg": 1, "abs": 1, "pos": 3,
                   **dict.fromkeys(("add", "sub", "mul", "div", "min", "max"), 2)}
        for field, variables in fields.items():
            stack, count = [(program[field], 1)], 0
            while stack:
                node, depth = stack.pop()
                count += 1
                if depth > 10 or count > 47:
                    return None
                if type(node) is str and node in variables:
                    continue
                if type(node) in (int, float) and -1000 <= node <= 1000:
                    continue
                if (type(node) is not list or not node or type(node[0]) is not str
                        or arities.get(node[0]) != len(node) - 1):
                    return None
                stack.extend((child, depth + 1) for child in node[1:])
        return program
    except (TypeError, ValueError, RecursionError):
        return None


def _receipt(slot, row, usage, prefix_digest):
    _need(row["id"] == slot and row["requested"] == PROFILE["model"]
          and row["effort"] == PROFILE["effort"], "request identity: " + slot)
    text = row["prompt"]
    marker = text.rfind('{"incumbent":')
    _need(marker >= 0 and _sha(text[:marker]) == prefix_digest
          and _sha(text) == row["prompt_sha256"], "prompt digest: " + slot)
    body = json.loads(text[marker:], object_pairs_hook=_unique)
    _need(text[marker:] == _wire(body), "noncanonical question: " + slot)
    start, end = _timestamp(row["started"]), _timestamp(row["finished"])
    _need(end >= start and type(row["seconds"]) in (int, float)
          and 0 <= row["seconds"] < math.inf, "invalid duration: " + slot)
    i, o, total, cache, reasoning = (row.get(k) for k in TOKENS)
    _need(all(k in row for k in TOKENS[:3]) and all(
        v is None or (type(v) is int and v >= 0) for v in (i, o, total, cache, reasoning))
        and total == (None if i is None or o is None else i + o)
        and (cache is None or i is None or cache <= i)
        and (reasoning is None or o is None or reasoning <= o), "token accounting: " + slot)
    cost, model = row["cost_usd"], row["actual_model"]
    _need(cost is None or (type(cost) in (int, float) and 0 <= cost < math.inf),
          "invalid fee: " + slot)
    _need(model is None or (type(model) is str and model.strip()), "invalid model: " + slot)
    _need(type(row.get("reconnections", 0)) is int and row.get("reconnections", 0) >= 0
          and type(row.get("https_retry", False)) is bool
          and type(row.get("model_unavailable", False)) is bool
          and ("exit" not in row or type(row["exit"]) is int), "transport fields: " + slot)

    raw, err = row.get("raw"), row.get("error")
    _need(err in ERRORS or err is None, "unknown failure: " + slot)
    _need(not row.get("model_unavailable") or err in ERRORS, "unavailable model: " + slot)
    _need(err != "timeout" or (raw is None and "exit" not in row), "invalid timeout: " + slot)
    _need(err != "transport_exception" or ("raw" not in row and "answer_sha256" not in row),
          "ambiguous exception: " + slot)
    _need("version" not in row or (isinstance(row["version"], str) and row["version"].strip()),
          "invalid CLI version: " + slot)
    if type(raw) is str:
        _need(row["answer_sha256"] == _sha(raw)
              and (len(raw) > PROFILE["maximum_chars"]) == (err == "oversize_response")
              and err not in {"timeout", "empty_response", "desktop_unavailable"},
              "reply or failure mismatch: " + slot)
    else:
        _need(err and err != "oversize_response" and "answer_sha256" not in row,
              "missing reply without failure: " + slot)
    if err == "transport_exception":
        _need(type(row.get("exception_type")) is str and row["exception_type"],
              "missing exception class: " + slot)
    else:
        _need("exception_type" not in row and "raw" in row, "missing reply field: " + slot)
    child = None
    if err is None:
        _need(row.get("exit") == 0, "undeclared CLI failure: " + slot)
        child = _child(raw)
        if child is None:
            err = "invalid_program"
    expected = {k: row.get(k) for k in DETAIL}
    expected["error"] = err
    _need(_wire(usage) == _wire(expected), "usage or failure mismatch: " + slot)
    return body, child, start, end


def _entry(p, arm, g, history, parsed):
    line = history[f"{p}-{arm}"]
    row = line[g-1]
    body, child, _, _ = parsed[row["slot"]]
    prior = history[f"{p}-{SOURCE[arm]}"][:g-1]
    incumbent = prior[-1]["installed"] if prior else DEFAULT
    tag = f"G{g} path {p} {arm}"
    _need((body["path"], body["round"]) == (p, g)
          and _wire(incumbent) == _wire(row["parent"]) == _wire(body["incumbent"])
          and _wire(row["child"]) == _wire(child), "parent or child binding: " + tag)
    notes = body["previous"]
    _need(type(notes) is list and len(notes) == g-1, "feedback length: " + tag)
    if g > 1:
        earlier = parsed[line[g-2]["slot"]][0]["previous"]
        _need(_wire(notes[:-1]) == _wire(earlier), "mutated prior feedback: " + tag)
    for j, (note, past) in enumerate(zip(notes, prior), 1):
        _need(note["g"] == j and note["action"] == past["action"]
              and _wire(note["program"]) == _wire(past["installed"])
              and type(note["table"]) is list and len(note["table"]) == 12,
              "feedback origin: " + tag)
        if past["action"] in ("initial", "failed"):
            _need(note["outer"] is None, "spurious outer review: " + tag)
        else:
            masked = arm in ("masked", "hidden")
            _need((note["outer"]["audit"] is None) == masked, "outer disclosure: " + tag)
    moved = row["reassigned"]
    _need(type(moved) is int and moved >= 0
          and (not moved or (g > 1 and arm in ("same", "rotated")))
          and (g == 1 or moved >= line[g-2]["reassigned"]), "permutation count: " + tag)
    valid = ("failed",) if child is None else (("initial",) if g == 1 else ("R", "W", "A"))
    action = row["action"]
    _need(action in valid, "inconsistent action: " + tag)
    installed = child if action in ("initial", "A") else incumbent
    _need(_wire(row["installed"]) == _wire(installed), "incorrect installed program: " + tag)
    delta = row["differences"]
    _need(type(delta) is list and len(delta) == 6 and all(type(d) is int for d in delta)
          and (action in ("R", "W", "A") or not any(delta)), "invalid difference vector: " + tag)
    return row


def _summary(slots, calls, usage):
    values = [usage[k] for k in slots]
    failures = Counter(r["error"] for r in values if r["error"])
    result = dict(n=len(slots), unique_requests=len(set(slots)), failed=sum(failures.values()),
                  failures=dict(sorted(failures.items())), timeout=failures["timeout"],
                  invalid_program=failures["invalid_program"],
                  actual_model_unknown=sum(r["actual_model"] is None for r in values),
                  reported_model_mismatch=sum(r["actual_model"] not in (None, PROFILE["model"])
                                              for r in values),
                  reported_models=dict(Counter(r["actual_model"] for r in values if r["actual_model"])),
                  cli_versions=dict(Counter(r["version"] for r in values if r["version"])),
                  unavailable=sum(calls[k].get("model_unavailable", False) for k in slots),
                  transport_exceptions=dict(Counter(calls[k]["exception_type"] for k in slots
                                                    if "exception_type" in calls[k])),
                  reconnections=sum(r["reconnections"] or 0 for r in values),
                  https_switches=sum(bool(r["https_retry"]) for r in values),
                  seconds_sum=round(math.fsum(r["seconds"] for r in values), 3))
    for name in TOKENS + ("cost_usd",):
        known = [r[name] for r in values if r[name] is not None]
        result[name] = dict(reported_sum=sum(known) if known else None, unknown=len(slots)-len(known))
    known = [r["total_tokens"] for r in values if r["error"] and r["total_tokens"] is not None]
    result["failed_known_tokens"] = sum(known) if known or not failures else None
    result["failed_unknown_tokens"] = sum(r["error"] is not None and r["total_tokens"] is None
                                          for r in values)
    for subtotal, total in (("cached_input_tokens", "input_tokens"),
                            ("reasoning_output_tokens", "output_tokens")):
        comparable = [r for r in values if r[total] is not None and r[subtotal] is not None]
        result[subtotal]["verified_subset"] = len(comparable)
        result[subtotal]["uncheckable_reported"] = sum(
            r[subtotal] is not None and r[total] is None for r in values)
    return result


def _pairs(g, rows, calls, usage, parsed):
    counts = Counter()
    for arms in rows.values():
        slots = {a: row["slot"] for a, row in arms.items()}
        x, y = slots["real"], slots["repeat"]
        _need(calls[x]["prompt"] == calls[y]["prompt"] and ((x == y) == (g == 1)),
              "repeat did not match the aligned request design")
        if g == 1:
            _need(len(set(slots.values())) == 1, "unshared initialization")
            counts["shared_start"] += 1
            continue
        if g == 2:
            _need(x == slots["fixed"] == slots["masked"] == slots["hidden"]
                  and slots["rotated"] == slots["same"], "G2 sharing mismatch")
        if g == 3:
            _need(slots["masked"] == slots["hidden"], "G3 sharing mismatch")
        counts["separate_requests"] += 1
        failed = (bool(usage[x]["error"]), bool(usage[y]["error"]))
        counts[{(False, False): "both_valid", (True, False): "real_failed",
                (False, True): "repeat_failed", (True, True): "both_failed"}[failed]] += 1
        if "answer_sha256" in calls[x] and calls[x]["answer_sha256"] == calls[y].get("answer_sha256"):
            counts["identical_replies"] += 1
        if not any(failed):
            counts["identical_valid_programs"] += int(_wire(parsed[x][1]) == _wire(parsed[y][1]))
            counts["same_action_when_valid"] += int(arms["real"]["action"] == arms["repeat"]["action"])
    return dict(counts)


def audit(root):
    """Return aggregates only. Raise on any inconsistent receipt, assignment or wave."""
    plan, book, calls, digest = _records(Path(root))
    usage, history = book["usage"], book["history"]
    parsed = {k: _receipt(k, row, usage[k], plan["sources"][INSTRUCTION]) for k, row in calls.items()}
    paths = range(1, PROFILE["paths"]+1)
    cells = [(p, arm) for p in paths for arm in ARMS]
    _need(set(history) == {f"{p}-{a}" for p, a in cells} and
          all(len(h) == PROFILE["generations"] for h in history.values()), "history coverage")
    physical, logical, waves, repeats, actions = {}, {}, {}, {}, {}
    by_arm = {a: {} for a in ARMS}
    barrier = _timestamp(plan["at"])
    all_slots, all_logical = [], []
    for g, order in enumerate(book["order"], 1):
        key = f"G{g}"
        shared, rows = {}, {p: {} for p in paths}
        seed = plan["seed"]
        for p, arm in sorted(cells, key=lambda pair: _sha(f"jobs|{seed}|{g}|{pair[0]}|{pair[1]}")):
            entry = _entry(p, arm, g, history, parsed)
            k = entry["slot"]
            token = (calls[k]["prompt"], arm == "repeat" and g > 1)
            expected = shared.setdefault(token, f"g{g}-p{p:02d}-{arm}")
            _need(k == expected, "wrong shared request: " + key)
            rows[p][arm] = entry
        _need(order == list(shared.values()), "physical dispatch order: " + key)
        repeats[key] = _pairs(g, rows, calls, usage, parsed)
        waves[key] = []
        for first in range(0, len(order), PROFILE["workers"]):
            batch = order[first:first+PROFILE["workers"]]
            start, end = min(parsed[k][2] for k in batch), max(parsed[k][3] for k in batch)
            _need(start >= barrier, "overlapping waves or registration: " + key)
            barrier = end
            waves[key].append(dict(n=len(batch), started=start.isoformat(), finished=end.isoformat()))
        slots = [rows[p][arm]["slot"] for p, arm in cells]
        physical[key] = _summary(order, calls, usage)
        logical[key] = _summary(slots, calls, usage)
        actions[key] = {}
        for arm in ARMS:
            by_arm[arm][key] = _summary([rows[p][arm]["slot"] for p in paths], calls, usage)
            actions[key][arm] = dict(Counter(rows[p][arm]["action"] for p in paths))
        all_slots.extend(order)
        all_logical.extend(slots)
    _need(len(all_slots) == len(calls) and set(all_slots) == set(calls), "unassigned receipt")
    physical["all"] = _summary(all_slots, calls, usage)
    logical["all"] = _summary(all_logical, calls, usage)
    for arm in ARMS:
        by_arm[arm]["all"] = _summary([r["slot"] for p in paths for r in history[f"{p}-{arm}"]],
                                      calls, usage)
    return dict(verified=True, seal_sha256=digest, requested=PROFILE, physical=physical,
                logical=logical, logical_by_arm=by_arm, actions=actions, waves=waves,
                aligned_resampling=repeats,
                max_abs_wall_seconds_difference=round(max(
                    abs((parsed[k][3]-parsed[k][2]).total_seconds()-calls[k]["seconds"])
                    for k in calls), 6))


if __name__ == "__main__":
    import sys
    print(json.dumps(audit(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent),
                     sort_keys=True, allow_nan=False, indent=2))
