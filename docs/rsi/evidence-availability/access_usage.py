"""Public accounting for every draft. Never multiply the shared first round by three."""
from collections import Counter, defaultdict
import csv
from io import StringIO
import math
import sys

from availability import HERE, document, need, pack, put, sha
import access_schema as s
import access_charges as audit
import access_contract as contract

LOCK = HERE/"completion.lock"
REPORT = HERE/"usage.json"
TABLE = HERE/"programs.csv"
METERS = ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens", "total_tokens",
          "reconnects", "seconds", "cost_usd")
FIELDS = tuple(s.parser.SYMBOLS)


def aggregate(rows):
    need(rows and len({r["case"] for r in rows}) == len(rows))
    active = [row["rule"] for row in rows if row["status"] == "valid"]
    counts = Counter(r["status"] for r in rows)
    need(set(counts) <= {"valid", "invalid_expression"} and counts["valid"] == len(active))
    need(all((row["rule"] is None) == (row["status"] == "invalid_expression") for row in rows))
    for program in active:
        s.parser.canonical(program)
    values, missing = {}, {}
    for key in METERS:
        observations = [row["usage"][key] if key in row["usage"] else row[key] for row in rows]
        data = [v for v in observations if v is not None]
        need(all(type(x) in (int, float) and x >= 0 and math.isfinite(x) for x in data))
        missing[key] = len(observations)-len(data)
        if key in ("seconds", "cost_usd"):
            values[key] = round(math.fsum(data), 8) if data else None
        else:
            need(all(type(x) is int for x in data))
            values[key] = sum(data) if data else None
    need(missing["total_tokens"] == 0)
    return dict(n=len(rows), valid=len(active), invalid=len(rows)-len(active),
                different=len({pack(d) for d in active}),
                distinct_fields={k: len({p[k] for p in active}) for k in FIELDS},
                requested=Counter(r["requested"] for r in rows), effort=Counter(r["effort"] for r in rows),
                confirmed_model=sum(r["confirmed_model"] for r in rows),
                confirmed_effort=sum(r["confirmed_effort"] for r in rows),
                sources=Counter(r["source"] for r in rows),
                total={k: None if missing[k] else v for k, v in values.items()},
                measured=values, missing=missing)


def summary(rows):
    cells, generations, arms = defaultdict(list), defaultdict(list), defaultdict(list)
    previous = {}
    expected = [k for g in s.ROUNDS for batch in s.groups(g) for k in batch]
    need([r["case"] for r in rows] == expected and len(expected) == s.COUNT == len({r["receipt"] for r in rows}))
    for row in rows:
        _, b, a, g = row["case"].split("-")
        cells[a+"_g"+g].append(row)
        generations[g].append(row)
        arms[a].append(row)
        previous[int(b), a, int(g)] = row["rule"]
    need(set(arms) == {"shared", *s.CONDITIONS} and len(cells) == 13 and len(generations) == 5)
    need(all(len(x) == 12 for x in cells.values()))
    changed = defaultdict(Counter)
    for b in range(12):
        shared = previous[b, "shared", 1]
        for arm in s.CONDITIONS:
            old = shared or s.parser.ZERO
            for i in (2, 3, 4, 5):
                current = previous[b, arm, i]
                delta = changed[arm+"_g"+str(i)]
                for field in FIELDS:
                    delta[field] += int(current is not None and current[field] != old[field])
                delta["any"] += int(current is not None and old != current)
                delta["absent"] += int(current is None)
                delta["unchanged_valid"] += int(old == current)
                old = current or old
    need(all(v["any"]+v["absent"]+v["unchanged_valid"] == 12 for v in changed.values()))
    return dict(aggregate=aggregate(rows), arms={k: aggregate(v) for k, v in arms.items()},
                generations={k: aggregate(v) for k, v in generations.items()},
                cells={k: aggregate(v) for k, v in cells.items()}, changed=changed)


def programs(rows):
    output = StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["case", "block", "arm", "generation", "status", "program_sha256", *FIELDS, *METERS,
                     "model_requested", "effort_requested", "confirmed_model", "confirmed_effort", "source"])
    for row in rows:
        _, b, a, g = row["case"].split("-")
        rule = row["rule"]
        code = sha(pack(rule)) if rule else None
        # A leading apostrophe keeps a minus-prefixed expression literal in spreadsheets.
        formulas = ["'"+rule[k] if rule else None for k in FIELDS]
        usage = [row["usage"][k] if k in row["usage"] else row[k] for k in METERS]
        writer.writerow([row["case"], int(b), a, int(g), row["status"], code, *formulas, *usage,
                         row["requested"], row["effort"], int(row["confirmed_model"]),
                         int(row["confirmed_effort"]), row["source"]])
    return output.getvalue().encode("ascii")


def finish(key, write):
    last = document(contract.files(5)[3], key)
    sig = last["signature"]
    protocol = contract.locked(sig)
    rows, _ = audit.earlier(6, sig, key, protocol)
    account = summary(rows)
    report = put(REPORT, pack(account), write)
    table = put(TABLE, programs(rows), write)
    result = dict(signature=sig, final=key, usage=report, programs=table, rows=sha(pack(rows)))
    return result, rows, account


def approved(key):
    seal = document(LOCK, key)
    copy, rows, account = finish(seal["final"], False)
    need(seal == copy and account["aggregate"]["n"] == s.COUNT)
    return seal, rows


def run(args):
    need(len(args) == 2 and args[0] in ("--record", "--check"))
    write = args[0] == "--record"
    if write:
        need(not any(f.exists() for f in (LOCK, REPORT, TABLE, HERE/"assessment.lock")))
    frozen, _, account = finish(s.digest(args[1]), write)
    totals = account["aggregate"]
    print("opportunities", totals["n"], "valid", totals["valid"], "different", totals["different"],
          "tokens", totals["total"]["total_tokens"])
    print("completion", put(LOCK, pack(frozen), write))


if __name__ == "__main__":
    run(sys.argv[1:])
