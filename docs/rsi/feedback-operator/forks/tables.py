"""Descriptive fork audit using only local receipts and archived costs. Stdout is Markdown."""
from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
from math import isclose, sqrt
from pathlib import Path
import re
from statistics import mean, median


ARMS = ("paired", "mixed", "pooled")
METHODS = (*ARMS, "parent", "empirical")
BRANCHES = ("reject", "accept", "rollback")
PACKETS = range(1, 61)
NAMES = {k: k.capitalize() for k in METHODS}
F = ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens", "total_tokens")
SCALE = 16000
T = 3.1058065155392804


def check(ok, message):
    if not ok:
        raise ValueError(message)


def close(x, y):
    check(type(x) in (int, float) and isclose(x, y, abs_tol=1e-10, rel_tol=0),
          "Inconsistent archived statistic")


def display(x):
    if x is None:
        return "NA"
    if type(x) is float:
        return f"{x:.6f}"
    return str(x)


def table(title, headings, rows):
    def line(row):
        check(len(row) == len(headings), "Incorrect column count")
        return "| " + " | ".join(map(display, row)) + " |"
    return "\n".join(["## "+title, "", line(headings), line(["---"]*len(headings)),
                      *(line(row) for row in rows)])


def percent(a, b):
    return f"{100*a/b:.2f}%" if b else "NA"


def ident(i, arm):
    return f"p{i:02}-{arm}"


def digest(text):
    return sha256(text.encode("utf8")).hexdigest()


def unique(pairs):
    obj = dict(pairs)
    check(len(obj) == len(pairs), "Duplicate JSON field")
    return obj


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique)


def load(root):
    """Check the original LF-normalized collection lock. No data from outside this directory."""
    def read(path):
        check(path.is_file() and not path.is_symlink(), "Missing or indirect input")
        return path.read_bytes()

    entries = parse(read(root/"locked.json"))
    calls = root/"calls"
    files = {ident(i, k)+".json" for i in PACKETS for k in ARMS}
    check(calls.is_dir() and not calls.is_symlink() and {p.name for p in calls.iterdir()} == files,
          "Incomplete receipt directory")
    check(set(entries) == {"plan.json", "proposals.json"} | {"calls/"+f for f in files},
          "Unexpected lock contents")

    def locked(name):
        body = read(root/name)
        check(sha256(body.replace(b"\r\n", b"\n")).hexdigest() == entries[name],
              "Receipt digest mismatch")
        return parse(body)

    return (locked("plan.json"), locked("proposals.json"),
            {f[:-5]: locked("calls/"+f) for f in sorted(files)},
            parse(read(root/"summary.json")), parse(read(root/"losses.json")))


def schedule(plan):
    seed = plan["seed"]
    check(re.fullmatch("[0-9a-f]{64}", seed), "Malformed assignment seed")

    def key(tag):
        return digest(f"vf-fork-v1|{seed}|{tag}")

    order = sorted(PACKETS, key=lambda i: key(f"packet|{i}"))
    expected = [[[i, k] for i in order[j:j+2] for k in sorted(ARMS, key=lambda a: key(f"order|{i}|{a}"))]
                for j in range(0, 60, 2)]
    check(expected == plan["waves"] and plan["workers"] == 6 and plan["reply_chars"] == 8000
          and plan["timeout"] == 360, "Unexpected launch plan")
    return [[ident(i, k) for i, k in wave] for wave in expected]


def delivered(plan, data, calls, report):
    expected = {ident(i, k) for i in PACKETS for k in ARMS}
    check(expected == set(plan["prompts"]) == set(data["usage"]) == set(data["results"]) == set(calls),
          "Incomplete schedule")
    check(set(data["parents"]) == set(map(str, range(1, 13))), "Missing parent")
    rules, complete = {}, []
    for i in PACKETS:
        parent = str((i-1) % 12 + 1)
        check(report["origin"][str(i)] == parent, "Parent mismatch")
        rules[i] = {"parent": data["parents"][parent]}
        for k in ARMS:
            slot = ident(i, k)
            call, result, usage = calls[slot], data["results"][slot], data["usage"][slot]
            check(call["id"] == slot and (result["packet"], result["parent"], result["arm"]) ==
                  (i, parent, k), "Wrong proposal identity")
            check(call["requested"] == plan["model"] == "gpt-6.3-astra"
                  and call["effort"] == plan["effort"] == "ultra", "Wrong request configuration")
            check(plan["prompts"][slot] == call["prompt_sha256"] == digest(call["prompt"]),
                  "Prompt changed")
            if isinstance(call.get("raw"), str):
                check(digest(call["raw"]) == call["answer_sha256"], "Changed answer")
            for field in (*F, "seconds", "version", "actual_model", "cost_usd", "reconnections", "https_retry"):
                check(call.get(field) == usage.get(field), "Usage fields changed")
            a, b = call.get("input_tokens"), call.get("output_tokens")
            check(call.get("total_tokens") == (None if None in (a, b) else a+b), "Token total changed")
            error = result["error"]
            check(error == usage["error"] and (error == call.get("error") or
                  (not call.get("error") and error == "invalid_program")), "Error code mismatch")
            if error:
                check(result["proposal"] is None, "Proposal retained on failure")
                rules[i][k] = rules[i]["parent"]
            else:
                check(call["exit"] == 0 and len(call["raw"]) <= 8000 and result["proposal"]
                      and parse(parse(call["raw"])["program"]) == result["proposal"],
                      "Delivered rule mismatch")
                rules[i][k] = result["proposal"]
        if all(not data["results"][ident(i, k)]["error"] for k in ARMS):
            complete.append(i)
    check(complete == report["complete"], "Complete subset changed")
    return rules, complete


def delivery(data, calls, report):
    usage, elapsed, issues, transport = [], [], [], []
    valid = {}
    for k in ARMS:
        rows = [calls[ident(i, k)] for i in PACKETS]
        errors = Counter(data["results"][ident(i, k)]["error"] for i in PACKETS)
        valid[k] = errors.pop(None, 0)
        ref = report["delivery"][k]
        check(ref["n"] == 60 and ref["success"] == valid[k] and ref["errors"] == dict(errors),
              "Delivery count changed")
        seconds = [row["seconds"] for row in rows]
        chars = [len(row["prompt"]) for row in rows]
        close(ref["elapsed_median"], median(seconds))
        elapsed.append([NAMES[k], 60, valid[k], 60-valid[k], sum(seconds), median(seconds), max(seconds),
                        sum(chars), min(chars), median(chars), max(chars)])
        for label, count in sorted(errors.items()):
            check(re.fullmatch("[A-Za-z0-9_ -]+", label), "Invalid failure category")
            issues.append([NAMES[k], label, count])
        for field in F:
            known = [row[field] for row in rows if row.get(field) is not None]
            missing = 60-len(known)
            check(ref["known"][field] == sum(known) and ref["missing"][field] == missing,
                  "Token summary changed")
            usage.append([NAMES[k], field.replace("_", " "), len(known), missing,
                          sum(known) if known else None, median(known) if known else None])
        costs = [r["cost_usd"] for r in rows if r.get("cost_usd") is not None]
        transport.append([NAMES[k], sum(bool(r.get("reconnections")) for r in rows),
                          sum(bool(r.get("https_retry")) for r in rows),
                          sum(r.get("actual_model") is None for r in rows),
                          60-len(costs), sum(costs) if costs else None])
    return valid, [
        table("Delivery, elapsed seconds and prompt length in characters",
              ["Arm", "Scheduled", "Valid", "Failed", "Sum s", "Median s", "Max s",
               "Total chars", "Min chars", "Median chars", "Max chars"], elapsed),
        table("Failure categories", ["Arm", "Reason", "Count"], issues or [["All", "None", 0]]),
        table("Reported token counts including interrupted calls",
              ["Arm", "Counter", "Reported", "Missing", "Known sum", "Known median"], usage),
        table("Transport notices and unavailable provider information",
              ["Arm", "Reconnected calls", "HTTPS retry calls", "Unknown served model",
               "Unknown cost", "Known USD"], transport),
    ]


def launches(waves, calls):
    def stamp(slot, field):
        value = datetime.fromisoformat(calls[slot][field].replace("Z", "+00:00"))
        check(value.tzinfo is not None, "Ambiguous clock")
        return value

    starts = {s: stamp(s, "started") for s in calls}
    ends = {s: stamp(s, "finished") for s in calls}
    precision = Counter()
    for call in calls.values():
        fraction = re.search(r"T\d\d:\d\d:\d\d(?:\.(\d+))?", call["started"])
        precision[len(fraction.group(1) or "")] += 1
    earlier = equal = 0
    for a, b in zip(waves, waves[1:]):
        gap = min(map(starts.get, b))-max(map(ends.get, a))
        earlier += gap.total_seconds() < 0
        equal += gap.total_seconds() == 0
    ranks = Counter()
    counts = Counter()
    for wave in waves:
        for scope, slots in (("Packet", wave[:3]), ("Packet", wave[3:]), ("Wave", wave)):
            for pos, slot in enumerate(slots, 1):
                name = NAMES[slot.split("-")[1]]
                lo = 1+sum(starts[s] < starts[slot] for s in slots)
                hi = sum(starts[s] <= starts[slot] for s in slots)
                if hi < pos:
                    result = "earlier"
                elif lo > pos:
                    result = "later"
                elif lo == hi:
                    result = "exact"
                else:
                    result = "ambiguous"
                counts[scope, name, result] += 1
                counts[scope, name, "tie"] += lo != hi
                if scope == "Packet":
                    ranks[name, pos, lo if lo == hi else 0] += 1
    return [
        table("Client start rank within each packet",
              ["Arm", "Submission rank", "Unique first", "Unique second", "Unique third", "Tied"],
              [[k, j, *(ranks[k, j, r] for r in (1, 2, 3, 0))]
               for k in map(NAMES.get, ARMS) for j in (1, 2, 3)]),
        table("Client starts relative to the planned submission rank",
              ["Scope", "Arm", "Earlier", "Exact and unique", "Later", "Compatible tie", "Any tie"],
              [[scope, k, *(counts[scope, k, r] for r in ("earlier", "exact", "later", "ambiguous", "tie"))]
               for scope in ("Packet", "Wave") for k in map(NAMES.get, ARMS)]),
        table("Recorded time precision and adjacent wave boundaries",
              ["Fractional digits and counts", "Distinct starts", "Start before previous finish",
               "Same timestamp at boundary", "Strictly later"],
              [[", ".join(f"{digits} digits ({n})" for digits, n in sorted(precision.items())),
                len(set(starts.values())), earlier, equal, len(waves)-1-earlier-equal]]),
    ]


def information(calls, rules):
    stats = {k: Counter() for k in BRANCHES}
    header = None
    affected = 0
    for i in PACKETS:
        states = {}
        for k in ARMS:
            prompt = calls[ident(i, k)]["prompt"]
            prefix, marker, body = prompt.rpartition("History:\n")
            if header is None:
                header = prefix
            check(marker and prefix == header, "Different instructions")
            obj = parse(body)
            check(obj["parent"] == rules[i]["parent"], "Different prompt parent")
            states[k] = obj["strata"]
        check(len(calls[ident(i, "paired")]["prompt"]) == len(calls[ident(i, "mixed")]["prompt"]),
              "Unexpected character imbalance")
        changed = total = 0
        seen = set()
        for paired, mixed, pooled in zip(*(states[k] for k in ARMS), strict=True):
            branch = paired["branch"]
            switched = paired["switched"]
            check(branch in BRANCHES and switched in (0, 1) and (branch, switched) not in seen,
                  "Invalid stratum")
            seen.add((branch, switched))
            fixed = lambda s: (s["branch"], s["switched"], s["totals"], s["bin_n"],
                               [row[:-1] for row in s["bins"]])
            check(fixed(paired) == fixed(mixed) == fixed(pooled), "Different features or totals")
            n = paired["totals"][0]
            total += n
            width = paired["bin_n"]
            original = [row[-1] for row in paired["bins"]]
            supplied = [row[-1] for row in mixed["bins"]]
            check(width == (n//5 if n >= 20 else 0) and len(original) == (5 if width else 0),
                  "Invalid bin dimensions")
            check(not paired["bag"] and not mixed["bag"] and pooled["bag"] == sorted(original)
                  and all(row[-1] is None for row in pooled["bins"]), "Pooled information changed")
            key = f"vf-operator-fork-labels-v1|{i}|{branch}|{switched}|"
            perm = sorted(range(len(original)), key=lambda j: digest(key+str(j)))
            check(supplied == [original[j] for j in perm], "Mixed assignment changed")
            for bundle in original:
                check(len(bundle) == 4 and min(bundle) >= 0 and sum(bundle[:2]) <= width,
                      "Invalid bin outcome")
            moved = sum(j != pos for pos, j in enumerate(perm))
            different = sum(a != b for a, b in zip(original, supplied))
            stats[branch].update(strata=1, small=int(width == 0), bins=len(perm), moved=moved,
                                 different=different, cases=n, repacked=width*different)
            changed += different
        check(total == 576, "Wrong historical packet size")
        affected += changed > 0
    stats["All"] = sum(stats.values(), Counter())
    return [
        table("Outcome reassignment in historical prompts",
              ["Branch", "Strata", "Totals only", "Bundles", "Position moved", "Value changed",
               "Changed fraction", "Cases in changed bins", "All cases"],
              [[k, r["strata"], r["small"], r["bins"], r["moved"], r["different"],
                percent(r["different"], r["bins"]), r["repacked"], r["cases"]] for k, r in stats.items()]),
        table("Packet consistency across the three arms",
              ["Matched parents and features", "Matched totals", "Matched outcome multisets",
               "Mixed differs in value", "Mixed identical in value"], [[60, 60, 60, affected, 60-affected]]),
    ]


def behavior(rules, losses, complete):
    rows = []
    for arm, ref in [(k, "parent") for k in ARMS]+[("paired", "mixed"), ("paired", "pooled")]:
        for subset, packets in (("Scheduled", PACKETS), ("Complete", complete)):
            params = vectors = cells = different = better = worse = 0
            for i in packets:
                a, b = losses[arm][str(i)], losses[ref][str(i)]
                changed = rules[i][arm] != rules[i][ref]
                check(changed or a == b, "Equal parameters yielded different group scores")
                params += changed
                vectors += a != b
                different += sum(x != y for x, y in zip(a, b, strict=True))
                cells += len(a)
                better += sum(a) < sum(b)
                worse += sum(a) > sum(b)
            n = len(packets)
            rows.append([NAMES[arm], NAMES[ref], subset, n, percent(params, n), percent(vectors, n),
                         percent(different, cells), better, worse, n-better-worse])
    return table("Parameter and observed loss differences",
                 ["Arm", "Reference", "Subset", "Packets", "Parameters differ", "Group vector differs",
                  "Group costs differ", "Lower mean", "Higher mean", "Equal mean"], rows)


def randomization(values):
    observed = abs(sum(values))
    count = 0
    bits = [(1 << j, 2*v) for j, v in enumerate(values) if v]
    start = sum(values)
    for r in range(1, 65536):
        mask = int(digest(f"vf-fork-test-v1|{r}")[-15:], 16)
        count += abs(start-sum(amount for bit, amount in bits if mask & bit)) >= observed
    return dict(count=count, draws=65535, p=(count+1)/65536)


def inference(losses, report, complete, delivered_counts):
    n = report["groups"]
    check(set(losses) == set(METHODS) and n >= 200, "Invalid panel")
    denom = 60*n*SCALE
    means, effects, secondary, decomposition, tests = [], [], [], [], []
    intervals = randomized = True
    for k in METHODS:
        rows = losses[k]
        check(set(rows) == set(map(str, PACKETS)) and all(len(row) == n and all(
              type(v) is int and 0 <= v <= 100*SCALE for v in row) for row in rows.values()),
              "Invalid group costs")
        point = sum(sum(row) for row in rows.values())/denom
        close(report["means"][k], point)
        parts = [report["action_pp"][k][a] for a in BRANCHES]
        close(sum(parts), point)
        means.append([NAMES[k], point, *parts])
        if k == "paired":
            continue
        ref = report["contrasts"][k]
        matrix = [[v-u for v, u in zip(rows[i], losses["paired"][i], strict=True)]
                  for i in map(str, PACKETS)]
        packet = list(map(sum, matrix))
        total = sum(packet)
        parents = [sum(packet[j::12]) for j in range(12)]
        groups = list(map(sum, zip(*matrix, strict=True)))
        point = total/denom
        close(ref["pp"], point)
        for key, values in (("by_packet", packet), ("by_parent", parents), ("by_group", groups)):
            for observed, value in zip(ref[key], values, strict=True):
                close(observed, value*len(values)/denom)

        def variance(values):
            m = len(values)
            return (m*sum(x*x for x in values)-total*total)/((m-1)*denom**2)

        pv, gv = variance(parents), variance(groups)
        close(ref["parent_se"], sqrt(pv))
        close(ref["group_se"], sqrt(gv))
        width = T*sqrt(pv+gv)
        low, high = point-width, point+width
        close(ref["adjusted"][0], low)
        close(ref["adjusted"][1], high)
        intervals &= low > 0.01
        leave = [(total-v)/(55*n*SCALE) for v in parents]
        for a, b in zip(ref["leave_parent"], leave, strict=True):
            close(a, b)
        effects.append([NAMES[k], point, sqrt(pv), sqrt(gv), low, high, min(leave), max(leave)])
        subset = sum(packet[i-1] for i in complete)
        kept = subset/(n*SCALE*len(complete)) if complete else None
        omitted = (total-subset)/(n*SCALE*(60-len(complete))) if len(complete) < 60 else None
        if complete:
            close(ref["complete_pp"], kept)
        else:
            check(ref["complete_pp"] is None, "No complete triple")
        secondary.append([NAMES[k], point, len(complete), kept, 60-len(complete), omitted])
        gains = [report["action_pp"][k][a]-report["action_pp"]["paired"][a] for a in BRANCHES]
        for a, x in zip(BRANCHES, gains):
            close(ref["action_pp"][a], x)
        close(sum(gains), point)
        decomposition.append([NAMES[k], *gains, point])
        if k in ARMS:
            result = randomization(packet)
            check(result == report["randomization"][k], "Inconsistent randomization test")
            randomized &= result["p"] < 0.025
            tests.append([NAMES[k], abs(total), result["count"], result["draws"], result["p"]])
    flags = report["criteria"]
    conditions = {"support": flags["support"], "delivery": min(delivered_counts.values()) >= 48,
                  "useful": intervals, "randomized": randomized}
    conditions["generation_benefit"] = all(conditions.values())
    check(all(type(v) is bool for v in flags.values()) and flags == conditions, "Wrong joint decision")
    return [
        table("Mean loss and contributions by original action in percentage points per period",
              ["Method", "Mean", "Refusal", "Continuation", "Withdrawal"], means),
        table("Savings with paired information and 99% intervals in percentage points",
              ["Comparator", "Saving", "Parent SE", "Group SE", "Lower", "Upper",
               "Drop parent min", "Drop parent max"], effects),
        table("Signed contributions to savings by original action",
              ["Comparator", "Refusal", "Continuation", "Withdrawal", "Total"], decomposition),
        table("Secondary sensitivity to complete delivery in percentage points",
              ["Comparator", "All", "Complete packets", "Complete mean", "Other packets", "Other mean"],
              secondary),
        table("Two-sided randomization tests using raw integer packet differences",
              ["Comparator", "Absolute sum", "At least as extreme", "Draws", "Adjusted by one, p"], tests),
        table("Prespecified criteria", ["Criterion", "Met"],
              [[label, "Yes" if flag else "No"] for label, flag in zip(
                  ("Primary sign support", "At least 48 valid proposals per arm",
                   "All four lower limits above 0.01 pp", "Both randomization p values below 0.025",
                   "Joint generation benefit"), conditions.values(), strict=True)]),
    ]


def render(plan, proposals, calls, summary, losses):
    waves = schedule(plan)
    rules, complete = delivered(plan, proposals, calls, summary)
    counts, delivery_tables = delivery(proposals, calls, summary)
    results = inference(losses, summary, complete, counts)
    notes = table("Scope and units", ["Quantity", "Reading"], [
        ["Design", "Each of 12 parent slots contributes five parallel packets. All arms share the "
         "same external groups. This one-step test cannot establish progress over generations."],
        ["Delivery", "All 60 slots per arm enter the primary comparison. A failed delivery reuses "
         "the parent. Complete triples are a selected subset. Missing token counts are unknown. "
         "Cached input and reasoning output are subsets. Summed seconds include concurrent work."],
        ["Launch timing", "Client time is recorded before starting the command. Fractional digits "
         "do not establish clock accuracy. A tied timestamp permits every position in its rank "
         "range. Earlier and later mean the entire range lies to one side of the assigned rank. "
         "These times cannot establish server order or exclude interference between calls."],
        ["Information", "Count displayed bins once each. A moved bundle can have an identical value. "
         "Cases in changed bins count membership only. The pooled format exposes the same bundles "
         "without bin labels and may differ in length."],
        ["Behavior", "Parameters and loss vectors are compared per packet. Group costs are compared "
         "per packet and document group. Equal means or group costs do not identify the actions taken."],
        ["Inference", "Positive savings mean lower paired loss. Intervals combine the 12 parent and "
         "document group standard errors in quadrature. Swap tests count ties and require no "
         "interference. The sign support flag comes from the primary analysis. Action contributions "
         "are archived summaries checked for additivity."],
    ])
    return "\n\n".join([notes, *delivery_tables, *launches(waves, calls), *information(calls, rules),
                         behavior(rules, losses, complete), *results])


if __name__ == "__main__":
    print(render(*load(Path(__file__).resolve().parent)))
