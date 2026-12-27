"""Independent scalar count for the development-only opportunity diagnostic.

Use only the original development projection, ledger and registration. The fixed
ballots are computed before any terminal comparisons. No deployment or fitting.
"""
from collections import Counter, defaultdict
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from itertools import accumulate
import json
from pathlib import Path

PREVIOUS = Path(__file__).resolve().parent.parent / "venue-editor"
_spec = spec_from_file_location("_scalar_check", PREVIOUS / "scalar_editor.py")
scalar = module_from_spec(_spec)
_spec.loader.exec_module(scalar)

PATHS = range(1, 13)
ARMS = ("real", "rotated", "same", "repeat", "masked", "hidden", "fixed")


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _identity(program):
    # JSON distinguishes 0 from 0.0, unlike Python dictionary equality.
    return json.dumps(program, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _ordering(seed, domain, indices):
    def fingerprint(i):
        return sha256(f"{seed}|opportunity-v1|{domain}|{i}".encode("utf8")).digest()
    return sorted(indices, key=fingerprint)


def _bank(ledger, order):
    occurrences = defaultdict(list)
    for p in PATHS:
        for arm in ARMS:
            path = ledger["history"][f"{p}-{arm}"]
            _require(len(path) == 5, "missing generation")
            for g, entry in enumerate(path[1:], 2):
                name = entry["slot"]
                _require(name.startswith(f"g{g}-p{p:02}-"), "wrong source or generation")
                _require((entry["child"] is None) == (entry["action"] == "failed"),
                         "unlabelled delivery failure")
                occurrences[name].append((p, _identity(entry["parent"]), _identity(entry["child"])))
    physical = [name for batch in ledger["order"][1:] for name in batch]
    _require(len(physical) == len(occurrences) and set(physical) == set(occurrences),
             "ledger coverage mismatch")
    by_source = defaultdict(list)
    for name, references in occurrences.items():
        _require(len(set(references)) == 1, "shared request has inconsistent programs")
        p, parent, child = references[0]
        _require((child == "null") == bool(ledger["usage"][name]["error"]),
                 "inconsistent failure receipt")
        by_source[p].append((name, parent, child))

    cuts = (0, 3, 6, 8, 10, 12)
    cohorts = [order[i:j] for i, j in zip(cuts, cuts[1:])]
    sources, kept, children, failures, duplicates, reused = {}, {}, {}, {}, {}, {}
    for t, cohort in enumerate(cohorts, 1):
        for p in cohort:
            rows = sorted(by_source[p])
            stats = dict(round=t, logical=sum(len(occurrences[k]) for k, _, _ in rows),
                         physical=len(rows), failed=0, duplicate=0, kept=0, same_program=0)
            for name, parent, child in rows:
                if child == "null":
                    failures[name] = ledger["usage"][name]["error"]
                    stats["failed"] += 1
                    continue
                if child in children:
                    reused[name] = children[child]
                children.setdefault(child, name)
                pair = (parent, child)
                if pair in kept:
                    duplicates[name] = kept[pair][0]
                    stats["duplicate"] += 1
                    continue
                kept[pair] = (name, p, t)
                stats["kept"] += 1
                stats["same_program"] += int(child == parent)
            sources[str(p)] = stats
    totals = {k: sum(s[k] for s in sources.values()) for k in
              ("logical", "physical", "failed", "duplicate", "kept", "same_program")}
    _require(totals["physical"] == totals["failed"] + totals["duplicate"] + totals["kept"],
             "incomplete proposal accounting")
    totals.update(shared_references=totals["logical"]-totals["physical"],
                  distinct_children=len(children), distinct_parents=len({pair[0] for pair in kept}))
    report = dict(source_paths=cohorts, by_source=sources, totals=totals, failures=failures,
                  repeated_child_of=reused, repeated_pair_of=duplicates,
                  offers_per_round=[sum(sources[str(p)]["kept"] for p in group) for group in cohorts])
    return kept, report


def _ballots(data, bank, order):
    sizes = data["blocks"]
    _require(len(sizes) == 360 and all(type(n) is int and n > 0 for n in sizes),
             "expected 360 journals")
    starts = list(accumulate(sizes, initial=0))
    targets = [data["statistics"][name] for name in ("adjusted", "title")]
    _require(all(len(x) == starts[-1] for x in targets), "block count mismatch")
    programs = {k: json.loads(k) for pair in bank for k in pair}
    cache = {}

    def utility(key, journal):
        index = (key, journal)
        if index not in cache:
            blocks = range(starts[journal], starts[journal+1])
            cache[index] = tuple(sum(scalar.evaluate(programs[key], rows[b])[3] for b in blocks)
                                 for rows in targets)
        return cache[index]

    def difference(pair, journal):
        before, after = (utility(k, journal) for k in pair)
        # Each utility adds four half-period gains. Average each predictor
        # within the journal, then average the two predictors and round once.
        x, y = [(new-old)/(4*sizes[journal]) for new, old in zip(after, before)]
        return round((x+y)/2)

    pending, withheld = {}, {}
    for seq in PATHS:
        for pair, (name, source, t) in bank.items():
            first = 30*(seq-1) + 6*(t-1)
            early = [difference(pair, j) for j in order[first:first+4]]
            act = "R" if sum(early[:2]) <= 0 else ("W" if sum(early) <= 0 else "A")
            ticket = (seq, name)
            _require(ticket not in pending, "repeated challenge within sequence")
            pending[ticket] = (source, t, act)
            withheld[ticket] = (pair, first+4)

    # No terminal journal was accessed before every ballot was recorded.
    final = []
    for ticket, (source, t, act) in pending.items():
        pair, first = withheld[ticket]
        c = sum(difference(pair, j) for j in order[first:first+2])
        sign = "positive" if c > 0 else "negative" if c < 0 else "tie"
        final.append((ticket[0], source, t, act, sign))
    _require(len(final) == 12*len(bank), "missing ballots")
    return final


def _screen(ballots, omit=None):
    observed = Counter()
    paths, errors = defaultdict(set), defaultdict(set)
    for seq, source, t, action, sign in ballots:
        if source == omit:
            continue
        observed[action, sign] += 1
        paths[action, sign].add(source)
        if sign == ("negative" if action == "A" else "positive"):
            errors[action, seq].add(t)
    by_action = {}
    for act in "RWA":
        matches = [[seq for seq in PATHS if {t, t+1} <= errors[act, seq]] for t in range(1, 5)]
        unique = sorted(set().union(*matches))
        signs = {k: dict(votes=observed[act, k], source_paths=len(paths[act, k]))
                 for k in ("positive", "negative", "tie")}
        by_action[act] = dict(sequences=len(unique), sequence_ids=unique,
                              by_adjacent_pair=[len(v) for v in matches],
                              signs=signs, votes=sum(v["votes"] for v in signs.values()),
                              passed=min(len(unique), signs["positive"]["source_paths"],
                                         signs["negative"]["source_paths"]) >= 6)
    return dict(votes=sum(observed.values()), by_action=by_action,
                passed=all(r["passed"] for r in by_action.values()))


def audit():
    plan = json.loads((PREVIOUS / "registration.json").read_bytes())
    ledger = json.loads((PREVIOUS / "ledger.json").read_bytes())
    raw = (PREVIOUS / "development.json").read_bytes().replace(b"\r\n", b"\n")
    _require(sha256(raw).hexdigest() == plan["sources"]["docs/rsi/venue-editor/development.json"],
             "development projection differs from registration")
    bank, sources = _bank(ledger, _ordering(plan["seed"], "source", PATHS))
    ballots = _ballots(json.loads(raw), bank, _ordering(plan["seed"], "journal", range(360)))
    return dict(development_only=True, proposals=sources, full=_screen(ballots),
                leave_one_source_out={str(p): _screen(ballots, omit=p) for p in PATHS})


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True, indent=2, allow_nan=False))
