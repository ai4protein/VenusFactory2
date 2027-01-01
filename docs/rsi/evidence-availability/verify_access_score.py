"""Recompute scores, action counts and horizons from the numerical release without the main scorer."""
from collections import Counter, defaultdict
import csv
from io import StringIO
import sys

import access_recompute as reconstruct
from availability import HERE, document, need, pack, read, sha

NAMES = {"common": "J", "common_no_credit": "J_zero", "common_no_outcomes": "J_blind",
         "active": "E", "frozen": "F", "empirical": "P", "no_credit": "E_zero",
         "no_outcomes": "E_blind", "no_adaptation": "E_cold"}
ACTIONS = ("keep", "install", "return")
COUNTS = ("keep install return offered_install offered_return beneficial_install harmful_install "
          "beneficial_return harmful_return wrong_install false_refusal wrong_return missed_return "
          "has_change strict_regret").split()
COSTS = ("n cost gain regret best_change gain_install gain_return cost_keep cost_install cost_return "
         "regret_keep regret_install regret_return").split()
CHANGES = ("n same_action improved worsened different_tie corrected introduced both_wrong both_best "
           "gain improvement loss").split()
SIGNS = ["harm", "small", "help"]
TIMES = ["n", *(x+"_"+y for x in SIGNS for y in SIGNS), "next_gain", "final_gain"]


def rows(raw):
    content = StringIO(raw.decode("ascii"))
    decoder = csv.DictReader(content)
    need(len(set(decoder.fieldnames)) == len(decoder.fieldnames))
    for row in decoder:
        need(None not in row and None not in row.values())
        yield row


def expense(values, labels):
    n = len(labels)
    need(len(values) == n and n in (1, 4))
    error = sum((1000-v if y else v)**2 for v, y in zip(values, labels, strict=True))
    return (error*4)//n


def track(path, start, later):
    truth = [[i] for i in start[1:]] + [later]
    return [(step[4], [None if a is None else expense(a, b) for a in step[5]])
            for step, b in zip(path, truth, strict=True)]


def sign(delta):
    return "small" if abs(delta) < 4000 else "harm" if delta < 0 else "help"


def minimum(v):
    return min(x for x in v if x is not None)


def score(row, earlier, later, conventional, baseline):
    paths = {k: track(row[k], earlier, later) for k in NAMES}
    result = {k: 4*expense(v, later) for k, v in baseline.items()}
    result["B"] = result.pop("fitted_update")
    result["K"] = result.pop("fixed_update")
    result["C"] = 4*expense(row["cold"], later)
    result["D"] = 4*expense(row["direct"], later)
    result["A"] = result["C"]-result["D"]
    for name, values in paths.items():
        costs = [y[i] for i, y in values]
        regrets = [y[i]-minimum(y) for i, y in values]
        result[NAMES[name]] = sum(costs) if name.startswith("common") else costs[-1]*4
        if name == "active":
            result["E_steps"] = sum(costs)
            result["E_regret"] = sum(regrets)
        elif name == "common":
            result["J_keep"] = sum(y[0] for _, y in values)
            result["J_regret"] = sum(regrets)
            result["J_best"] = sum(minimum(y) for _, y in values)
            prefix = 0
            for i, (_, y) in enumerate(values, 1):
                keys = row[name][i-1][1]
                actual = min((sum((a-1000*b)**2 for a, b in zip(conventional[key], earlier[:i])), j)
                             for j, key in enumerate(keys) if key is not None)[1]
                prefix += y[actual]
            result["J_prefix"] = prefix
    if row["generation"] == 5:
        extra = []
        for (action, _), options in zip(paths["active"], row["branches"], strict=True):
            endpoint = [expense(b[0], later) if b else None for b in options]
            need(4*endpoint[action] == result["E"])
            extra.append((action, endpoint))
        paths["terminal"] = extra
    return result, paths


def note(action, costs):
    base, loss = costs[0], costs[action]
    chosen = ACTIONS[action]
    available = [k for k in (1, 2) if costs[k] is not None]
    items = {chosen}
    excess = loss-minimum(costs)
    data = Counter(n=1, cost=loss, regret=excess, gain=base-loss)
    data["cost_"+chosen] = loss
    data["regret_"+chosen] = excess
    if excess > 0:
        items.add("strict_regret")
    if available:
        items.add("has_change")
        data["best_change"] = base-min(costs[k] for k in available)
    if action:
        data["gain_"+chosen] = base-loss
    for k in available:
        name = ACTIONS[k]
        items.add("offered_"+name)
        if costs[k] >= base+4000:
            items.add("harmful_"+name)
            if k == action:
                items.add("wrong_"+name)
        if costs[k] <= base-4000:
            items.add("beneficial_"+name)
            if action == 0:
                items.add(["", "false_refusal", "missed_return"][k])
    data.update(items)
    return items, data


def compare(current, changed):
    a, initial = current
    b, other = changed
    need(initial == other)
    delta = initial[b]-initial[a]
    result = Counter(n=1, gain=delta, improvement=max(0, delta), loss=max(0, -delta))
    result[("same_action" if a == b else "different_tie" if not delta
            else "improved" if delta > 0 else "worsened")] += 1
    best = minimum(initial)
    result[{(True, True): "both_best", (False, False): "both_wrong",
            (True, False): "corrected", (False, True): "introduced"}[
                initial[a] == best, initial[b] == best]] += 1
    return result


class Readback:
    def __init__(self):
        self.action = defaultdict(Counter)
        self.journals = defaultdict(set)
        self.difference = defaultdict(Counter)
        self.horizons = defaultdict(Counter)
        for a in ("paired", "displaced", "withheld"):
            for k in (1, 2, 3, 4):
                for option in ("return", "install"):
                    for exposed in ("enacted", "available"):
                        self.horizons[a, k, option, exposed]["n"] = 0

    def outcomes(self, journal, row, past, tracks):
        arm, generation, block = row["arm"], row["generation"], row["block"]
        for label, options in tracks.items():
            for i, (action, losses) in enumerate(options, 1):
                affected, amounts = note(action, losses)
                for turn in (i, 0):
                    key = (arm, generation, label, turn)
                    self.action[key].update(amounts)
                    for item in affected:
                        self.journals[key, item].add(journal)
        reference = tracks["common"]
        earlier = {name: tracks[name] for name in ("common_no_credit", "common_no_outcomes")}
        previous = past[block, arm]
        need(len(previous) == generation-1)
        if len(previous):
            earlier["previous"] = previous[-1]
        if len(previous) in (2, 4):
            earlier["first"] = previous[0]
        if len(previous) == 4:
            earlier["third"] = previous[2]
        previous.append(reference)
        for label, choices in earlier.items():
            for i, pair in enumerate(zip(reference, choices, strict=True), 1):
                tally = compare(*pair)
                self.difference[arm, generation, label, i].update(tally)
                self.difference[arm, generation, label, 0].update(tally)
        if generation == 5:
            for t, ((k, short), (decision, final)) in enumerate(zip(tracks["active"], tracks["terminal"],
                                                                  strict=True), 1):
                need(k == decision and (t < 4 or short == final))
                for j in (1, 2):
                    need((short[j] is None) == (final[j] is None))
                    if short[j] is None:
                        continue
                    start, end = short[0]-short[j], final[0]-final[j]
                    label = sign(start)+"_"+sign(end)
                    for subset in (["available", "enacted"] if j == k else ["available"]):
                        bucket = self.horizons[arm, t, ACTIONS[j], subset]
                        bucket.update(n=1, next_gain=start, final_gain=end)
                        bucket[label] += 1

    def tables(self, files):
        for name, entries, labels in (("actions", self.action, COSTS+COUNTS),
                                      ("changes", self.difference, CHANGES),
                                      ("horizons", self.horizons, TIMES)):
            seen = set()
            for row in rows(files[name]):
                if name == "horizons":
                    ix = row.pop("arm"), int(row.pop("turn")), row.pop("option"), row.pop("subset")
                else:
                    ix = row.pop("arm"), int(row.pop("generation")), row.pop("version"), int(row.pop("turn"))
                need(ix in entries and ix not in seen)
                seen.add(ix)
                outcome = {k: entries[ix][k] for k in labels}
                if name == "actions":
                    outcome.update({"groups_"+k: len(self.journals[ix, k]) for k in COUNTS})
                need(outcome == {k: int(x) for k, x in row.items()}, f"incorrect {name} row {ix}")
            need(len(seen) == len(entries))


def verify(files, records, labels, reference, programs, orders):
    book = Readback()
    actual = iter(rows(files["cells"]))
    checked = 0
    for i, (group, confirmed, seal) in enumerate(zip(records, labels, orders, strict=True)):
        observed = group["known"]
        journal = reconstruct.reconstruct(reference, group["x"], observed, i, programs)
        raw = pack(journal)
        need(seal["bytes"] == len(raw) and seal["numerical"] == sha(raw) and seal["index"] == i)
        baseline, _, fixed = reconstruct.conventional(reference, group["x"], observed)
        past = defaultdict(list)
        for item in journal["results"]:
            metric, tracks = score(item, observed, confirmed, fixed, baseline)
            row = next(actual)
            need(row.pop("arm") == item["arm"])
            metric.update(journal=i, block=item["block"], generation=item["generation"],
                          own=int(group["own"]), previous=int(group["previous"]))
            need(metric == {k: int(v) for k, v in row.items()}, "cost readback")
            book.outcomes(i, item, past, tracks)
            checked += 1
        if (i+1) % 32 == 0:
            print("checked", i+1, "journal groups", flush=True)
    need(next(actual, None) is None and checked == 180*len(records))
    book.tables(files)
    return checked


def evidence(key):
    """Walk the public checksum chain in reverse. Independent of the private compressed archive."""
    measured = document(HERE/"measurements.lock", key)
    release = document(HERE/"outcomes.lock", measured["release"])
    outcomes = document(HERE/"outcomes.json", release["outcomes"])
    checked = document(HERE/"decisions_replayed.lock", release["replayed"])
    archive = document(HERE/"decisions.lock", checked["choices"])
    front = document(HERE/"observations.lock", archive["observed"])
    inputs = document(HERE/"observations.json", front["observations"])
    design = document(HERE/"assessment.lock", front["plan"])
    completed = document(HERE/"completion.lock", design["completed"])
    need(completed["signature"] == design["writing"])
    ledger = completed["final"]
    replies = []
    for g in range(5, 0, -1):
        accepted = document(HERE/f"verified_g{g}.lock", ledger)
        frozen = document(HERE/f"delivery_g{g}.lock", accepted["closure"])
        need(frozen["records"] == accepted["records"])
        requests = document(HERE/f"packet_g{g}.lock", frozen["plan"])
        need(requests["signature"] == completed["signature"] and requests["generation"] == g)
        need(requests["messages"] == front["messages"][g-1])
        receipts = document(HERE/f"charges_g{g}.json", frozen["records"])
        need(sha(pack([[r["case"], r["rule"]] for r in receipts["responses"]])) == accepted["programs"])
        replies[:0] = receipts["responses"]
        ledger = requests["previous"]
    need(ledger is None and completed["rows"] == sha(pack(replies)))
    need(checked["results"] == archive["summary"])
    need(checked["verified"] == sum(k["records"] for k in checked["results"].values()))
    desired = {"supplements", "text"}
    need(all(set(v) == desired for v in [measured["tasks"], outcomes, archive["records"], inputs["tasks"]]))
    for role, values in archive["records"].items():
        counts = checked["results"][role]
        need(counts["path"] == sha(pack([r["numerical"] for r in values])))
        need(len(values) == len(inputs["tasks"][role]) == len(outcomes[role]) == counts["groups"])
        need(len(values)*180 == counts["records"])
    return measured, inputs, outcomes, replies, archive, design


def run(args):
    need(len(args) == 1)
    measurement, inputs, outcomes, records, paths, _ = evidence(args[0])
    offer_sets = reconstruct.programs(records)
    for task in ("supplements", "text"):
        output = measurement["tasks"][task]
        observed, truth = inputs["tasks"][task], outcomes[task]
        tables = {k: read(HERE/f"{k}_{task}.csv", output["files"][k])
                  for k in ("cells", "actions", "changes", "horizons")}
        total = verify(tables, observed, truth, inputs["references"][task], offer_sets, paths["records"][task])
        need(output["summary"] == dict(cells=total, positions=len(observed),
             earlier=sum(sum(x["known"]) for x in observed), later=sum(map(sum, truth))))
        print(task, total, "reconstructed cells and verified action summaries", flush=True)


if __name__ == "__main__":
    run(sys.argv[1:])
