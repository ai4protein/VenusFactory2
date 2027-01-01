"""Grade the next decision after changing one prior reward. Preserve events that did not change a choice."""
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import product
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]/"src"))
from availability import document, need, pack, put, read, sha
import access_error_memory as memory
import verify_access_score as peer
from access_actions import report

UNIT = 4_000_000
LOCK = HERE/"credit_costs.lock"
OUTPUT = HERE/"credit_costs.csv"
KEYS = ("task", "arm", "generation", "review", "sample", "previous", "mask")
COUNTS = ("n", "dual", "journals", "blocks", "credit_changed", "decision_changed", "help", "harm", "tie")
COSTS = ("ordinary_cost", "masked_cost", "gain_units", "mean_gain")
MATCH = (1, 3, 5)
EDITS = ("error", "outcome")


def number(total, count):
    return format(float(Fraction(total, UNIT*count)), ".12f") if count else ""


def common_events(records):
    """Retain identical previous actions and event types at a fixed menu position."""
    locations = defaultdict(dict)
    for b, arm, g, common, _ in records:
        if g in MATCH:
            locations[b, arm][g] = {tuple(line[:4]) for line in common}
    need(len(locations) == 36 and all(set(v) == set(MATCH) for v in locations.values()))
    return {a: set.intersection(*stored.values()) for a, stored in locations.items()}


class Summary:
    def __init__(self):
        self.notes = defaultdict(Counter)
        self.papers = defaultdict(set)
        self.blocks = defaultdict(set)

    def record(self, index, block, key, observed, reply, next_cost, dual):
        credit, action = observed
        changed, other = reply
        a, b = next_cost[action], next_cost[other]
        need(a is not None and b is not None)
        need(action == other or credit != changed)
        if key[-1] == "error" and key[-2] not in memory.ERROR:
            need(observed == reply)
        self.papers[key].add(index)
        self.blocks[key].add(block)
        self.notes[key].update(n=1, dual=int(dual), credit_changed=int(credit != changed),
                               decision_changed=int(action != other), help=int(b > a), harm=int(b < a),
                               tie=int(b == a and action != other), ordinary_cost=a, masked_cost=b, gain_units=b-a)

    def include(self, facts, events, known, later, cell_table):
        shared = common_events(events)
        for item, (b, arm, g, common, active) in zip(facts["results"], events, strict=True):
            i = facts["index"]
            need((b, arm, g) == (item["block"], item["arm"], item["generation"]))
            score = cell_table[i, b, arm, g]
            for review, group in (("common", common), ("active", active)):
                path = peer.track(item[review], known, later)
                need(sum(v[a] for a, v in path) == score[review])
                eligible = {}
                for t, (choice, cost) in enumerate(path[:3], 1):
                    for j in (1, 2):
                        if cost[j] is not None:
                            code = memory.category(choice, j, (cost[0]-cost[j])//4)
                            if code is not None:
                                eligible[t, j] = (choice, code)
                need(len(group) == len(eligible))
                times = Counter(t for t, _ in eligible)
                for row in group:
                    t, previous, option, kind, original, *changed = row
                    need(eligible.pop((t, option)) == (previous, kind) and len(changed) == len(EDITS))
                    need(path[t][0] == original[1])
                    samples = ["all"]
                    if review == "common" and g in MATCH and tuple(row[:4]) in shared[b, arm]:
                        samples.append("matched")
                    for sample in samples:
                        for mode, alt in zip(EDITS, changed, strict=True):
                            self.record(i, b, (arm, g, review, sample, kind, mode),
                                        original, alt, path[t][1], times[t] == 2)
                need(not eligible)

    def emit(self, task):
        rows = []
        strata = [(g, k, "all") for g, k in product(range(1, 6), ("common", "active"))]
        strata.extend((g, "common", "matched") for g in MATCH)
        for arm, (g, k, sample), prior, method in product(memory.writer.ARMS, strata, memory.TYPES.values(), EDITS):
            key = (arm, g, k, sample, prior, method)
            item = self.notes[key]
            item.update(journals=len(self.papers[key]), blocks=len(self.blocks[key]))
            need(item["decision_changed"] == item["help"]+item["harm"]+item["tie"])
            need(item["gain_units"] == item["masked_cost"]-item["ordinary_cost"])
            rows.append((task, *key, *(item[f] for f in COUNTS+COSTS[:-1]), number(item["gain_units"], item["n"])))
        need(len(rows) == len(self.notes) == 624)
        return rows


def columns(blob, positions):
    table = {}
    for row in peer.rows(blob):
        key = int(row["journal"]), int(row["block"]), row["arm"], int(row["generation"])
        need(key not in table)
        table[key] = dict(common=int(row["J"]), active=int(row["E_steps"]))
    need(len(table) == positions*180)
    return table


def rebuilt(sample, rules, positions, task):
    ref = sample["references"][task]
    for i, (item, seal) in enumerate(zip(sample["tasks"][task], positions[task], strict=True)):
        facts = memory.replay.reconstruct(ref, item["x"], item["known"], i, rules)
        raw = pack(facts)
        need(sha(raw) == seal["numerical"] and len(raw) == seal["bytes"] and seal["index"] == i)
        yield item, facts


def run(args):
    need(len(args) == 3 and args[0] in ("--record", "--check"))
    create = args[0] == "--record"
    if create:
        need(not LOCK.exists() and not OUTPUT.exists())
    scheme = document(memory.LOCK, args[1])
    need(scheme["sources"] == memory.revision())
    stage, sample, targets, rows, archive, _ = peer.evidence(args[2])
    need(document(HERE/"outcomes.lock", stage["release"])["replayed"] == scheme["verified"])
    if create:
        _, ref, original = memory.study.masked(archive["observed"])
        need(original == rows)
        engine, programs = memory.primary, memory.forward.library(rows)
    else:
        ref = sample["references"]
        engine, programs = memory.peer.alternative, memory.replay.programs(rows)
    lines = []
    for task in memory.inputs.TASKS:
        expected = scheme["records"][task]
        source = archive["records"]
        ledger = read(HERE/f"cells_{task}.csv", stage["tasks"][task]["files"]["cells"])
        table = columns(ledger, len(expected))
        store = Summary()
        stream = (memory.study.archive.stream(task, sample, source) if create else
                  rebuilt(sample, programs, source, task))
        for i, ((item, journal), actual, required) in enumerate(zip(stream, targets[task], expected, strict=True)):
            need(journal["index"] == i)
            records = engine(ref[task], item, journal, programs)
            need(sha(pack(records)) == required)
            store.include(journal, records, item["known"], actual, table)
            if (i+1) % 32 == 0:
                print("read", task, i+1, flush=True)
        lines.extend(store.emit(task))
    receipt = dict(choices=args[1], measured=args[2], table=put(OUTPUT, report(KEYS+COUNTS+COSTS, lines), create))
    print("credit costs", put(LOCK, pack(receipt), create))


if __name__ == "__main__":
    run(sys.argv[1:])
