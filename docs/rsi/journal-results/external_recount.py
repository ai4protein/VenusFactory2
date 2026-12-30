"""Audit the released numerical record of a four-generation bibliographic comparison.

This reader imports neither a writer nor either scoring program. All comparisons use
integers. Its optional summaries describe mechanisms and cannot change the decision.
"""

import json
import sys
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent / "journal-generalization"
ARMS = ("matched", "reassigned", "absent")
REF = ("root", "audit", "margin", "joint", "method", "pair", "ridge", "no_return")
NAMED = ("always", "audit", "margin", "no_return", "stale", "suppressed")
ACTIONS = ("keep", "install", "restore")
ORDER = {"Y": "adapted", "C": "cold", "R": "rotated", "S": "approval"}
BLOCKS = range(8)
JOURNALS = range(24, 256)
G = range(5)
DEN = 24 * 24 * 4 * 10**6
N = len(BLOCKS) * len(JOURNALS)
SCALE = N * DEN
STAGES = (
    "commitments.json",
    "reconstruction.lock",
    "support.lock",
    "choices.lock",
    "cold.lock",
    "verified.lock",
    "terminal.lock",
    "results.lock",
)
METHOD = "3607a8ec89e5e2cbc53391c0a1173508940fdd37d0aec30aafb0d0d01d89d081"


def check(condition, message="inconsistent release"):
    if not condition:
        raise ValueError(message)


def read(name, expected):
    path = STUDY / name
    check(path.parent == STUDY and path.resolve() == path and not path.is_symlink())
    raw = path.read_bytes()
    check(sha256(raw).hexdigest() == expected, "digest of " + name)
    if name.endswith(".jsonl"):
        return [json.loads(line) for line in raw.splitlines()]
    return json.loads(raw)


def lineage(key):
    stages = {}
    for name in reversed(STAGES):
        record = read(name, key)
        check(record["method"] == METHOD)
        stages[name] = record
        if name != STAGES[0]:
            key = record["commitments" if name == "reconstruction.lock" else "prior"]
    check(read("methods.lock", METHOD)["planned"]["targets"] == 232)
    check(stages["choices.lock"]["files"] == stages["cold.lock"]["files"] == stages["verified.lock"]["files"])
    check(stages["terminal.lock"]["rows"] == 928 and stages["support.lock"]["rows"] == 3168)
    return stages


def values(codes, options, pay):
    """Select by position and sum the shared number of slots, with no floating point."""
    check(len(options) == 24 and len(pay) == 8)
    menus = []
    for group in options:
        check(2 <= len(group) <= 3 and len(set(group)) == len(group))
        check(all(k in "01234567" for k in group))
        menus.append(tuple(pay[int(k)] for k in group))
    out = []
    for word in codes:
        check(len(word) == 24)
        score = 0
        for group, ch in zip(menus, word, strict=True):
            check(ch in "012" and int(ch) < len(group))
            score += group[int(ch)]
        out.append(score)
    return out


def menu_cost(item, observed):
    check(len(observed) == 8)
    check(all(len(v) == 4 and all(type(x) is int and 0 <= x <= 10**6 for x in v) for v in observed))
    direct = [sum(v) * 24 for v in observed]
    refs = {k: values([item["selectors"][k]], item["primary"], direct)[0] for k in REF}
    check(all(not v % 24 for v in refs.values()))
    judges = [refs[k] // 24 for k in REF]
    return direct, judges, refs


def trace(rows, scores, suppress=False):
    """Rebuild the stack including blocked offers and actual previous installations."""
    check(len(rows) == 4 and len(scores) == 5)
    stack, series, records = [0], [scores[0]], []
    for g, entry in enumerate(rows, 1):
        actor, previous, label, target, ratings = entry
        check(actor == stack[-1] and previous == (stack[-2] if len(stack) > 1 else None))
        options = {"keep": scores[actor]}
        if ratings is None:
            check(label in ("failed", "repeat"))
            selected = "keep"
        else:
            check(len(ratings) == 2 + int(previous is not None) and ratings[0] == 0)
            check(all((i == 1 and value is None) or type(value) is int for i, value in enumerate(ratings)))
            if ratings[1] is not None:
                options["install"] = scores[g]
            if previous is not None and not suppress:
                options["restore"] = scores[previous]
            selected = max(options, key=lambda name: ratings[ACTIONS.index(name)])
            check(label == selected)
        if selected == "install":
            stack.append(g)
        elif selected == "restore":
            stack.pop()
        check(target == stack[-1] and scores[target] == options[selected])
        records.append((options, selected, label))
        series.append(scores[target])
    return series, records


def summarize_slot(options, chosen, label):
    """An error need not be harmful relative to retaining the incumbent."""
    check(chosen in options and "keep" in options and set(options) <= set(ACTIONS))
    kept, selected = options["keep"], options[chosen]
    best = max(options.values())
    delta = selected - kept
    result = Counter(
        slots=1,
        opportunities=int(len(options) > 1),
        install_eligible=int("install" in options),
        return_eligible=int("restore" in options),
        forced=int(label in ("failed", "repeat")),
        gain=delta,
        regret=best - selected,
        achieved=selected,
        keep=kept,
        optimum=best,
        best_tie=int(sum(v == best for v in options.values()) > 1),
    )
    if result["forced"]:
        result["forced_" + label] = 1
    result["chosen_" + chosen] = 1
    result["gain_" + chosen] = delta
    result["regret_" + chosen] = best - selected
    for tag, threshold in (("any_", 1), ("material_", DEN // 200)):
        offer = options.get("install", kept) - kept >= threshold
        prior = options.get("restore", kept) - kept >= threshold
        for k, present in (("install", offer), ("return", prior), ("both", offer and prior)):
            if present:
                result[tag + "better_" + k] = 1
                if chosen == "keep":
                    result[tag + "missed_" + k] = 1
        if best - selected >= threshold:
            result[tag + "errors"] = 1
            result[tag + "error_" + chosen] = 1
            result[tag + "regret_" + chosen] = best - selected
        if -delta >= threshold:
            result[tag + "harm_" + chosen] = 1
            result[tag + "loss_" + chosen] = -delta
        if delta >= threshold:
            result[tag + "help_" + chosen] = 1
    return result


def cross_terms(y22, y23, y32, y33):
    """Use both orders of substituting the choice and update rules.

    The first two outputs are twice the average single substitution effects.
    This representation preserves halves as exact integers.
    """
    update = y32 - y22 + y33 - y23
    choice = y23 - y22 + y33 - y32
    check(update + choice == 2 * (y33 - y22))
    return {
        "update_twice": update,
        "choice_twice": choice,
        "interaction": y33 - y32 - y23 + y22,
        "both": y33 - y22,
        "update_first": y32 - y22,
        "choice_first": y23 - y22,
    }


def profiles(catalog, picks, verified, pay):
    direct, judges, refs = pay
    result = {}
    for key, code in ORDER.items():
        origin = catalog["approval" if key == "S" else "primary"]
        result[key] = values(picks["choices"][code], origin, judges if key == "S" else direct)
        check(result[key] == verified["scores"][code] and len(result[key]) == 5)
    for k, name in (("C", "L"), ("R", "H")):
        result[name] = [a - b for a, b in zip(result["Y"], result[k], strict=True)]
    check(result["Y"][0] == refs["root"])
    actions = None
    for name in ("active", *NAMED):
        v, detail = trace(picks["paths"][name], result["Y"], name == "suppressed")
        check(v == verified["paths"][name])
        if name == "active":
            actions = detail
            result["P"] = v
        else:
            result[name] = v
    mixed = {}
    for combo in ("update2_choice3", "update3_choice2"):
        mixed[combo] = {}
        for key in ("Y", "C", "R"):
            code = ORDER[key]
            number = values([picks["hybrid"][combo][code]], catalog["primary"], direct)[0]
            check(number == verified["hybrid"][combo][code])
            mixed[combo][key] = number
        mixed[combo]["L"] = mixed[combo]["Y"] - mixed[combo]["C"]
        mixed[combo]["H"] = mixed[combo]["Y"] - mixed[combo]["R"]
    pieces = {}
    for name in ("Y", "C", "R", "L", "H"):
        series = result[name]
        pieces[name] = cross_terms(series[2], mixed["update2_choice3"][name], mixed["update3_choice2"][name], series[3])
    return result, actions, pieces


def differences(profiles_by_arm, refs):
    m = profiles_by_arm["matched"]
    for a in ARMS:
        check(all(profiles_by_arm[a][k][0] == m[k][0] for k in "YCRLHSP"))
    out = {"learn/benefit": m["L"][4], "learn/link": m["H"][4], "learn/link_change": m["H"][4] - m["H"][1]}
    for k, label, section in (
        ("Y", "adapted", "learn"),
        ("L", "learning", "learn"),
        ("S", "approval", "judge"),
        ("P", "native", "judge"),
    ):
        prefix = section + "/" + label
        primary = m[k]
        delta = primary[4] - primary[1]
        out[prefix + "_change"] = delta
        out[prefix + "_root"] = primary[4] - primary[0]
        for arm in ARMS[1:]:
            v = profiles_by_arm[arm][k]
            out[prefix + "_change_" + arm] = delta - v[4] + v[1]
            out[prefix + "_final_" + arm] = primary[4] - v[4]
        for g in range(1, 5):
            out[f"step/{label}_{g}"] = primary[g] - primary[g - 1]
    for name in ("method", "ridge", "audit", "joint"):
        out["learn/selector_" + name] = m["Y"][4] - refs[name]
    for name in NAMED:
        out["judge/authority_" + name] = m["P"][4] - m[name][4]
    check(len(out) == 53)
    return out


def verdict(points, record, final):
    check(len(points) == N and len(record["effects"]) == 53)
    check(
        [record[k] for k in ("draws", "seed", "family", "estimable", "generations", "journals", "blocks")]
        == [50000, 729053, 57, 53, 4, 232, 8]
    )
    check(record["alpha"] == [1, 1140])
    check(record["decision"]["handoff"] is None)
    supported = []
    reasons = {}
    for key, item in record["effects"].items():
        blocks = [sum(points[b, j][key] for j in JOURNALS) for b in BLOCKS]
        units = [sum(points[b, j][key] for b in BLOCKS) for j in JOURNALS]
        total = sum(blocks)
        check(total == sum(units) == item["total"] and item["denominator"] == SCALE)
        check(blocks == item["blocks"])
        check(item["signs"] == [sum(v > 0 for v in r) for r in (blocks, units)])
        check(item["worst_without_journal"] == total - max(units))
        check(item["worst_without_block"] == total - max(blocks))
        reasons[key] = [
            s
            for s, v in (
                ("block signs", item["signs"][0] < 6),
                ("block deletion", total <= max(blocks)),
                ("journal deletion", total <= max(units)),
            )
            if v
        ]
        for kind in ("blocks", "journals", "crossed"):
            interval = item["intervals"][kind]
            a, b = interval["adjusted"]
            c, d = interval["lo"]
            e, f = interval["hi"]
            check(min(b, d, f) > 0 and a * d <= b * c and c * f <= e * d)
            if a <= 0:
                reasons[key].append(kind + " lower bound")
        check(item["passes"] == (not reasons[key]))
        if not reasons[key]:
            supported.append(key)
    decision = record["decision"]["base"]
    minimum = [
        k
        for k in (
            "learn/benefit",
            "learn/adapted_root",
            "learn/learning_change",
            "judge/approval_root",
            "judge/native_root",
        )
        if record["effects"][k]["total"] * 200 < SCALE
    ]
    check(decision["below_resolution"] == minimum)
    check(decision["sustained"] == (not minimum and len(supported) == 53) == final["joint"])
    check(len(supported) == final["directional"])
    return {
        "passed": sorted(supported),
        "reasons": reasons,
        "below_resolution": minimum,
        "sustained": decision["sustained"],
    }


class Audit:
    def __init__(self):
        self.events = defaultdict(Counter)
        self.profiles = defaultdict(Counter)
        self.units = defaultdict(Counter)
        self.mix = defaultdict(Counter)
        self.gates = defaultdict(Counter)
        self.blocks = defaultdict(Counter)
        self.alternatives = Counter()
        self.points = {}

    def add(self, b, j, catalog, truth, votes, utilities, evidence):
        check((b, j) not in self.points and b in BLOCKS and j in JOURNALS)
        check(j == catalog["unit"] and j == votes["unit"] == utilities["unit"] == evidence["unit"])
        check(b == votes["block"] == utilities["block"] == evidence["block"])
        pay = menu_cost(catalog, truth)
        for key, value in pay[2].items():
            self.alternatives[key] += value
        all_arms = {}
        for arm in ARMS:
            series, actions, pieces = profiles(catalog, votes["arms"][arm], utilities["arms"][arm], pay)
            all_arms[arm] = series
            for g in G:
                cell = {k: row[g] for k, row in series.items()}
                self.profiles[arm, g].update(cell)
                self.units[arm, g, j].update(cell)
                self.blocks[arm, g, b].update(cell)
                if g == 0:
                    continue
                slot = summarize_slot(*actions[g - 1])
                check(slot["gain"] == series["P"][g] - series["P"][g - 1])
                self.events[arm, g].update(slot)
                check(slot["gain_keep"] == 0)
                check(slot["gain"] == slot["gain_install"] + slot["gain_restore"])
                self.gates[arm, g].update(changes(series, actions, g))
            for k, result in pieces.items():
                self.mix[arm, k].update(result)
        difference = differences(all_arms, pay[2])
        check(difference == evidence["differences"])
        self.points[b, j] = difference

    def check_errors(self, taxonomy):
        exact = {(x["arm"], x["generation"]): x for x in taxonomy if x["level"] == "native_gate"}
        check(len(exact) == 12 and exact.keys() == self.events.keys())
        for (arm, g), events in self.events.items():
            ref = exact[arm, g]
            check(ref["denominator"] == SCALE)
            check(events["slots"] == N)
            check(events["gain"] == self.profiles[arm, g]["P"] - self.profiles[arm, g - 1]["P"])
            check(events["regret"] == events["optimum"] - events["achieved"])
            for k, v in events.items():
                check(v == ref["counts"].get(k, 0) + ref["numerators"].get(k, 0), "decision " + k)
            for tag in ("any_", "material_"):
                check(
                    events[tag + "error_keep"]
                    == events[tag + "missed_install"] + events[tag + "missed_return"] - events[tag + "missed_both"]
                )
                check(events[tag + "errors"] == sum(events[tag + "error_" + a] for a in ACTIONS))
                for act in ACTIONS:
                    for prefix in ("error_", "harm_", "help_"):
                        k = tag + prefix + act
                        check(events[k] == ref["counts"].get(k, 0))
                    for prefix in ("regret_", "loss_"):
                        k = tag + prefix + act
                        check(events[k] == ref["numerators"].get(k, 0))
            for act in ACTIONS:
                key = "chosen_" + act
                check(events[key] == ref["counts"].get(key, 0))
            gates = self.gates[arm, g]
            check(gates["net"] == events["gain"])
            check(gates["proposals"] + gates["distance"] == gates["net"])
            check(gates["lost"] + gates["won"] + gates["unchanged"] == N)
        for (arm, k), terms in self.mix.items():
            check(terms["both"] == self.profiles[arm, 3][k] - self.profiles[arm, 2][k])
            check(terms["update_twice"] + terms["choice_twice"] == 2 * terms["both"])

    def finish(self, estimates, final, taxonomy):
        self.check_errors(taxonomy)
        verification = verdict(self.points, estimates, final)
        return {
            "denominator": SCALE,
            "n": N,
            "journal_count": len(JOURNALS),
            "blocks": len(BLOCKS),
            "contrasts": len(self.points) * 53,
            "verdict": verification,
            "comparators": self.alternatives,
            "history": {a: [self.profiles[a, g] for g in G] for a in ARMS},
            "gate": {a: [self.events[a, g] for g in range(1, 5)] for a in ARMS},
            "paired": {a: [self.gates[a, g] for g in range(1, 5)] for a in ARMS},
            "g2g3": {a: {k: self.mix[a, k] for k in "YCRLH"} for a in ARMS},
            "by_block": {a: [[self.blocks[a, g, b] for g in G] for b in BLOCKS] for a in ARMS},
            "journal_steps": {a: [self.journal_step(a, g) for g in range(1, 5)] for a in ARMS},
        }

    def journal_step(self, arm, g):
        result = {}
        for metric in "YCRLHSP":
            values = [self.units[arm, g, j][metric] - self.units[arm, g - 1, j][metric] for j in JOURNALS]
            result[metric] = {
                "increased": sum(x > 0 for x in values),
                "decreased": sum(x < 0 for x in values),
                "same": values.count(0),
            }
        return result


def changes(series, actions, g):
    """Change in active utility equals the draft change plus change in the active-draft gap."""
    prior, current = series["P"][g - 1 : g + 1]
    before, after = series["Y"][g - 1 : g + 1]
    offered, selected, label = actions[g - 1]
    out = Counter(
        net=current - prior,
        proposals=after - before,
        distance=(current - after) - (prior - before),
        lost=int(current < prior),
        won=int(current > prior),
        unchanged=int(current == prior),
    )
    out["proposal_better"] = int(after > before)
    out["proposal_worse"] = int(after < before)
    out["proposal_unchanged"] = int(after == before)
    if "install" in offered:
        check(offered["install"] == after)
        out["eligible_installs"] = 1
        if after > prior:
            out["superior_proposals"] = 1
            if selected == "keep":
                out["declined_superior"] = 1
    if label in ("repeat", "failed"):
        check(current == prior and selected == "keep")
    return out


def rebuild(key):
    """Use only files authenticated by the released numerical manifests."""
    chain = lineage(key)
    final = chain["results.lock"]
    locked = final["files"] | chain["verified.lock"]["files"]

    def load(name):
        return read(name, locked[name])

    panels = load("menus.jsonl")
    ranks = load("ranks.json")["rows"]
    check([j for j, _ in ranks] == list(JOURNALS))
    check([v["unit"] for v in panels] == list(JOURNALS))
    points = iter(load("points.jsonl"))
    audit = Audit()
    for b in BLOCKS:
        choices = load(f"choices_{b}.jsonl")
        utilities = load(f"utilities_{b}.jsonl")
        for (j, truth), panel, picks, scored in zip(ranks, panels, choices, utilities, strict=True):
            audit.add(b, j, panel, truth["mrr"], picks, scored, next(points))
    check(next(points, None) is None)
    return {"results": key, **audit.finish(load("estimates.json"), final, load("terminal_errors.json"))}


def encoded(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def main(argv):
    check(len(argv) == 2 and argv[0] in {"--save", "--verify"})
    check(len(argv[1]) == 64 and all(c in "0123456789abcdef" for c in argv[1]))
    summary = rebuild(argv[1])
    data = encoded(summary)
    file = HERE / "recount.json"
    check(file.resolve() == file and not file.is_symlink())
    if argv[0] == "--save":
        with file.open("xb") as stream:
            stream.write(data)
    check(data == file.read_bytes())
    print("verified", summary["contrasts"], "component contrasts", sha256(data).hexdigest())


if __name__ == "__main__":
    main(sys.argv[1:])
