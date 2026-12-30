"""Pre-score bounds from legal choices alone and a post-score exact reconstruction."""

import os
import sys
from collections import Counter
from pathlib import Path

import external_recount as r

check = r.check
WIDTH = 8
SLOTS = 24
MASS = SLOTS * SLOTS
FLOOR = 83_333
CEILING = 1_000_000
SPAN = 4 * (CEILING - FLOOR)
DIRECTIONS = ("Y", "C", "R", "L", "H", "S", "P")
MINIMUM = {"learn/benefit", "learn/adapted_root", "learn/learning_change", "judge/approval_root", "judge/native_root"}
OUTPUT = r.HERE / "distinguishability.json"
RAW = [f"choices_{b}.jsonl" for b in r.BLOCKS]
CHAIN = r.STAGES[:6]
VERIFIED = CHAIN[-1]
check(VERIFIED == "verified.lock" and r.DEN == 4 * MASS * CEILING)


def validate(key):
    check(type(key) is str and len(key) == 64 and all(x in "0123456789abcdef" for x in key))


def isolation(write):
    """Within this interpreter even a successful read of ranking inputs must be impossible."""
    allowed = {r.STUDY / k for k in (*CHAIN, "menus.jsonl", "methods.lock", *RAW)}
    allowed.add(OUTPUT)

    def guard(event, args):
        if event in {
            "socket.connect",
            "socket.getaddrinfo",
            "os.system",
            "subprocess.Popen",
            "os.remove",
            "os.rename",
            "os.exec",
            "os.posix_spawn",
        }:
            raise PermissionError("sealed computation")
        if event != "open" or not isinstance(args[0], (str, bytes, os.PathLike)):
            return
        name, _, flags = args
        p = Path(os.path.abspath(os.fsdecode(name)))
        if p not in allowed or p.resolve() != p:
            raise PermissionError("unapproved study input")
        if (flags or 0) & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
            if not write or p != OUTPUT or not flags & os.O_EXCL:
                raise PermissionError("unapproved write")

    sys.addaudithook(guard)
    for name in [
        "terminal.lock",
        "results.lock",
        "visible_0.jsonl",
        "terminal_0.jsonl",
        "numeric.json",
        "ranks.json",
        "points.jsonl",
        "estimates.json",
        "ratings_0.jsonl",
    ]:
        try:
            with (r.STUDY / name).open("rb"):
                raise ValueError("read guard")
        except PermissionError:
            continue
        except FileNotFoundError as exc:
            raise ValueError("read guard did not run") from exc


def provenance(key):
    validate(key)
    raw = {}
    for name in reversed(CHAIN):
        entry = r.read(name, key)
        raw[name] = entry
        check(entry["method"] == r.METHOD)
        if name != "commitments.json":
            key = entry["commitments" if name == "reconstruction.lock" else "prior"]
    receipts = [raw[k]["files"] for k in CHAIN[-3:]]
    check(receipts[0] == receipts[1] == receipts[2] and len(receipts[0]) == 19)
    check(r.read("methods.lock", r.METHOD)["planned"]["targets"] == 232)
    return receipts[0]


def selected(slots, word):
    check(len(slots) == len(word) == SLOTS)
    out = []
    for row, i in zip(slots, word, strict=True):
        check(2 <= len(row) <= 3 and len(row) == len(set(row)))
        check(all(token in "01234567" for token in row))
        check(i in "012" and int(i) < len(row))
        out.append(int(row[int(i)]))
    return tuple(out)


def direct(selections):
    check(len(selections) == SLOTS and all(type(k) is int and 0 <= k < WIDTH for k in selections))
    counts = Counter(selections)
    return tuple(counts[k] * SLOTS for k in range(WIDTH))


def approval(indices, references):
    check(len(indices) == SLOTS and len(references) == WIDTH)
    result = [0] * WIDTH
    for idx in indices:
        check(type(idx) is int and 0 <= idx < WIDTH and len(references[idx]) == SLOTS)
        for m in references[idx]:
            check(type(m) is int and 0 <= m < WIDTH)
            result[m] += 1
    return tuple(result)


def subtract(x, y):
    return tuple(a - b for a, b in zip(x, y, strict=True))


def means(vectors):
    return tuple(map(sum, zip(*vectors, strict=True)))


def upper(vector):
    check(len(vector) == WIDTH and all(type(n) is int for n in vector) and sum(vector) == 0)
    return sum(n for n in vector if n > 0) * SPAN


def basis(menu, votes):
    refs = [selected(menu["primary"], menu["selectors"][k]) for k in r.REF]
    table = {k: direct(seq) for k, seq in zip(r.REF, refs, strict=True)}
    output = {}
    records = {}
    for arm in r.ARMS:
        choice = votes[arm]["choices"]
        panel = {}
        labels = {}
        for k, source in r.ORDER.items():
            tag = "approval" if k == "S" else "primary"
            labels[k] = [selected(menu[tag], word) for word in choice[source]]
            panel[k] = [approval(ids, refs) if k == "S" else direct(ids) for ids in labels[k]]
        check(panel["Y"][0] == table["root"])
        for name in ("active", *r.NAMED):
            stack, _ = r.trace(votes[arm]["paths"][name], list(r.G), name == "suppressed")
            dest = "P" if name == "active" else name
            panel[dest] = [panel["Y"][active] for active in stack]
            if name == "active":
                labels["installed"] = stack
                labels["P"] = [labels["Y"][active] for active in stack]
        for k, c in (("L", "C"), ("H", "R")):
            panel[k] = [subtract(panel["Y"][g], panel[c][g]) for g in r.G]
        for k, rows in panel.items():
            check(len(rows) == 5 and all(sum(v) == (0 if k in {"L", "H"} else MASS) for v in rows))
        output[arm] = panel
        records[arm] = labels
    indiv = []
    for m in range(WIDTH):
        methods = {k: values[m] for k, values in table.items()}
        series = {a: {k: [x[m] for x in arr] for k, arr in s.items()} for a, s in output.items()}
        indiv.append(r.differences(series, methods))
    coefficients = {k: tuple(item[k] for item in indiv) for k in indiv[0]}
    check(len(coefficients) == 53 and all(sum(v) == 0 for v in coefficients.values()))
    return coefficients, records, output


def transitions(info, panel):
    history = []
    for g in r.G:
        counts = Counter()
        active = info["installed"][g]
        check(0 <= active <= g)
        counts["active_" + str(active)] = 1
        counts["submitted_active"] = int(active == g)
        counts["new_control"] = int(g > 0 and active != info["installed"][g - 1])
        counts["active_differs_from_draft"] = int(panel["Y"][g] != panel["P"][g])
        counts["incumbent_uses_root"] = int(g > 0 and info["installed"][g - 1] == 0)
        counts["incumbent_uses_last_draft"] = int(g > 0 and info["installed"][g - 1] == g - 1)
        if g:
            for k in DIRECTIONS:
                delta = subtract(panel[k][g], panel[k][g - 1])
                counts[k + "_nonzero"] = int(any(delta))
                counts[k + "_positive_mass"] = sum(x for x in delta if x > 0)
                if k in info:
                    flips = sum(a != b for a, b in zip(info[k][g], info[k][g - 1], strict=True))
                    counts[k + "_different_slots"] = flips
                    counts[k + "_any_slot"] = int(flips > 0)
                    counts[k + "_cancels"] = int(flips > 0 and not any(delta))
                    check(not any(delta) or flips)
        history.append(counts)
    return history


def bounds(name, cells, blocks, journals):
    """These maxima share a terminal method vector across all writers on one journal."""
    check(set(cells) == {(b, j) for b in blocks for j in journals})
    totals = {j: means([cells[b, j] for b in blocks]) for j in journals}
    limits = {j: upper(v) for j, v in totals.items()}
    cap = sum(limits.values())
    per_block = [sum(upper(cells[b, j]) for j in journals) for b in blocks]
    after_journal = cap - max(limits.values())
    after_block = min(sum(upper(subtract(totals[j], cells[b, j])) for j in journals) for b in blocks)
    informative = sum(v > 0 for v in per_block)
    denominator = len(cells) * r.DEN
    reasons = []
    if not cap:
        reasons.append("invariant")
    if informative < 6:
        reasons.append("fewer than six blocks")
    if not after_block:
        reasons.append("a block deletion removes all differences")
    if not after_journal:
        reasons.append("a journal deletion removes all differences")
    if name in MINIMUM and cap * 200 < denominator:
        reasons.append("below resolution")
    return {
        "cells": len(cells),
        "denominator": denominator,
        "cell_nonzero": sum(any(v) for v in cells.values()),
        "block_nonzero": informative,
        "journal_nonzero": sum(v > 0 for v in limits.values()),
        "max_numerator": cap,
        "smallest_leave_block_max": after_block,
        "smallest_leave_journal_max": after_journal,
        "block_maxima": per_block,
        "necessary_failures": reasons,
    }


def count(key):
    files = provenance(key)
    menus = r.read("menus.jsonl", files["menus.jsonl"])
    check([m["unit"] for m in menus] == list(r.JOURNALS))
    counts = {a: [Counter() for _ in r.G] for a in r.ARMS}
    by_block = {a: [[Counter() for _ in r.G] for _ in r.BLOCKS] for a in r.ARMS}
    vectors = {}
    for b, f in enumerate(RAW):
        dataset = r.read(f, files[f])
        for row, menu in zip(dataset, menus, strict=True):
            j = menu["unit"]
            check(row["unit"] == j and row["block"] == b)
            coeffs, detail, methods = basis(menu, row["arms"])
            for name, v in coeffs.items():
                vectors.setdefault(name, {})[b, j] = v
            for a in r.ARMS:
                for g, changes in enumerate(transitions(detail[a], methods[a])):
                    counts[a][g].update(changes)
                    by_block[a][b][g].update(changes)
    out = {k: bounds(k, t, r.BLOCKS, r.JOURNALS) for k, t in sorted(vectors.items())}
    check(len(out) == 53 and MINIMUM.issubset(out))
    check(all(counts[a][0]["active_0"] == r.N for a in r.ARMS))
    return {"verified": key, "counts": counts, "by_block": by_block, "effects": out}, vectors


def dot(coefficients, scores):
    check(len(scores) == WIDTH and all(type(x) is int and 4 * FLOOR <= x <= 4 * CEILING for x in scores))
    value = sum(x * y for x, y in zip(coefficients, scores, strict=True))
    check(abs(value) <= upper(coefficients))
    return value


def verify_results(key):
    validate(key)
    chain = r.lineage(key)
    status = chain["results.lock"]["files"]
    report, coefficients = count(chain["terminal.lock"]["prior"])
    check(r.encoded(report) == OUTPUT.read_bytes())
    ranks = r.read("ranks.json", status["ranks.json"])
    check([j for j, _ in ranks["rows"]] == list(r.JOURNALS))
    observed = {j: [sum(x) for x in row["mrr"]] for j, row in ranks["rows"]}
    points = r.read("points.jsonl", status["points.jsonl"])
    check([(row["block"], row["unit"]) for row in points] == [(b, j) for b in r.BLOCKS for j in r.JOURNALS])
    summed = Counter()
    for row in points:
        j = row["unit"]
        index = (row["block"], j)
        calculated = {k: dot(items[index], observed[j]) for k, items in coefficients.items()}
        check(calculated == row["differences"])
        summed.update(calculated)
    measures = r.read("estimates.json", status["estimates.json"])
    for k, v in report["effects"].items():
        item = measures["effects"][k]
        check(summed[k] == item["total"] and abs(summed[k]) <= v["max_numerator"])
        check(max(abs(x) - u for x, u in zip(item["blocks"], v["block_maxima"], strict=True)) <= 0)
        check(item["worst_without_block"] <= v["smallest_leave_block_max"])
        check(item["worst_without_journal"] <= v["smallest_leave_journal_max"])
        check(not item["passes"] or not (set(v["necessary_failures"]) - {"below resolution"}))
    print("contrast reconstruction", len(points) * len(coefficients), "passed")


def run(args):
    check(len(args) == 2)
    operation, key = args
    validate(key)
    if operation == "--crosscheck":
        verify_results(key)
        return
    check(operation in ("--save", "--verify"))
    writing = operation == "--save"
    if writing:
        check(not any((r.STUDY / f).exists() for f in r.STAGES[6:]))
        check(not any(r.STUDY.glob("terminal_*.jsonl")) and not OUTPUT.exists())
    isolation(writing)
    report, _ = count(key)
    content = r.encoded(report)
    if writing:
        with OUTPUT.open("xb") as f:
            f.write(content)
    check(OUTPUT.read_bytes() == content)
    print("pre-score bound", len(report["effects"]), r.sha256(content).hexdigest())


if __name__ == "__main__":
    run(sys.argv[1:])
