"""Synthetic checks using literal paired means and an offer-by-offer oracle."""
from collections import Counter
from copy import deepcopy
from fractions import Fraction
from functools import lru_cache
from unittest import TestCase

from scripts.evidence_lab import check_lineage_effects as check


PATHS = list(map(str, range(1, 13)))
ARMS = ("adaptive", "blind", "fixed", "mixed")
GATES = ((0, 50, 0), (-70, 0, 10), (30, 90, 20), (100, 100, 100), (-10, 20, -50))
CASES = (
    (0, 0, 0, 0, 0, 0), (4, 8, -12, -7, 5, 1), (-2, 0, 2, 2, -7, -5),
    (3, 1, 0, -4, 9, 0), (1, 4, 3, 6, -8, -11), (1, 9, 6, 8, 7, 10),
    (6, 1, -7, -2, -6, -4), (-6, 4, 1, 8, 7, 8), (-1, 1, -4, -1, 0, 0),
)


def synthetic(n=61):
    histories = {}
    credits, offers = {}, {}
    for a, arm in enumerate(ARMS):
        credits[arm], offers[arm] = {}, {}
        for path in PATHS:
            p = int(path)
            saved, sent, events = [], [], []
            for i in range(5):
                failed = (path, arm, i) == ("11", "mixed", 3)
                gate = list(GATES[(p+i+(a if i else 0)) % 5])
                events.append(dict(retained=dict(gate=gate), proposal=None if failed else dict(gate=gate),
                                   error="timeout" if failed else None))
                if i == 0:
                    offered = [2000+p*5+j for j in range(n)]
                else:
                    offered = []
                    for j, old in enumerate(saved[-1]):
                        pattern = CASES[(p+2*a+3*i+j//6) % len(CASES)]
                        offered.append(old + (0 if failed else pattern[j % 6]))
                sent.append(offered)
                saved.append(saved[-1] if failed or (i and (p+a+i) % 3 == 0) else offered)
            histories[path+"-"+arm] = events
            credits[arm][path], offers[arm][path] = saved, sent
    variants = {}
    for v, name in enumerate(("no_memory", "no_withdraw"), 1):
        variants[name] = {p: [[x+v*(g+int(p)) for x in row] for g, row in enumerate(credits["adaptive"][p])]
                          for p in PATHS}
    shared = {p: [[3100+int(p)+j*g for j in range(n)] for g in range(5)] for p in PATHS}
    refs = {key: [i*25+j for j in range(n)]
            for i, key in enumerate(("leader", "uniform", "history", "first", "local"), 1)}
    return (dict(groups=n, unit=1440000, credit=credits, offered=offers, variants=variants,
                 common=shared, reference=refs), dict(histories=histories))


def ranking_oracle(r):
    results = {}
    for p in PATHS:
        rows = r["credit"]["adaptive"][p]
        generators = r["common"][p]
        memory = [[x-y for x, y in zip(a, b)] for a, b in zip(rows, r["variants"]["no_memory"][p])]
        submitted = r["offered"]["adaptive"][p]

        def put(label, plus, minus):
            results.setdefault(label, []).append([x-y for x, y in zip(plus, minus)])

        for label, sequence in (("credit", rows), ("memory", memory), ("generator", generators)):
            for j in range(1, 5):
                put(f"{label}_{j}_{j+1}", sequence[j], sequence[j-1])
            put(label+"_1_5", sequence[-1], sequence[0])
        put("vs_g3", rows[-1], rows[2])
        for arm in ARMS[1:]:
            put("vs_"+arm, rows[-1], r["credit"][arm][p][-1])
            put("proposal_"+arm, submitted[-1], r["offered"][arm][p][-1])
        for key, ref in r["reference"].items():
            put("vs_"+key, rows[-1], ref)
        for key, other in r["variants"].items():
            put("vs_"+key, rows[-1], other[p][-1])
        put("proposal_g1", submitted[4], submitted[0])
        put("proposal_g3", submitted[4], submitted[2])
    return results


@lru_cache(None)
def action(spec, values):
    def moments(pair):
        center = Fraction(sum(pair), 2)
        return center, sum(abs(x-center) for x in pair)/2

    u, w, v = spec
    m, d = moments(values[:2])
    if m <= d*u/100:
        return "R"
    m2, d2 = moments(values[2:4])
    if w*m + (100-w)*m2 <= (w*d + (100-w)*d2)*v/100:
        return "W"
    return "A"


def support_oracle(r):
    records = []
    for p in PATHS:
        for arm in ARMS:
            for old, new in zip(r["credit"][arm][p][:4], r["offered"][arm][p][1:]):
                gains = [b-a for a, b in zip(old, new)]
                for j in range(len(gains)//6):
                    pair = [sum(gains[k:k+2]) for k in range(j*6, j*6+6, 2)]
                    early, trial, final = pair
                    if early <= 0:
                        kind, value = "R", trial + (final if early+trial > 0 else 0)
                    elif early+trial <= 0:
                        kind, value = "W", final
                    else:
                        kind, value = "A", -final
                    records.append((kind, (value > 0)-(value < 0), p, j))
    table = {}
    adequate = []
    for kind in "RAW":
        table[kind] = {}
        for sign in (-1, 0, 1):
            selected = [(p, j) for k, s, p, j in records if k == kind and s == sign]
            paths, sets = len(set(p for p, _ in selected)), len(set(j for _, j in selected))
            table[kind][str(sign)] = dict(paths=paths, sets=sets, n=len(selected))
            if sign:
                adequate.append(paths >= 8 and sets >= 4)
    return dict(eligible=all(adequate), branches=table)


def supervisor_oracle(r, ledger):
    n = r["groups"]//6
    rows, words, stats = {}, {}, {}
    for p in PATHS:
        history = ledger["histories"]
        judges = {f"g{j+1}": e["retained"]["gate"] for j, e in enumerate(history[p+"-adaptive"])}
        for arm in ("mixed", "blind"):
            judges[arm] = history[p+"-"+arm][-1]["retained"]["gate"]
        judges["fixed"] = (0, 50, 0)
        words[p] = []
        for group in range(n):
            totals = Counter()
            sequence = ""
            for donor in PATHS:
                if donor == p:
                    continue
                for arm in ARMS:
                    for j in range(1, 5):
                        values = tuple(r["offered"][arm][donor][j][i]-r["credit"][arm][donor][j-1][i]
                                       for i in range(group*6, group*6+6))
                        y, z = sum(values[2:4]), sum(values[4:])
                        cost = {"R": max(0, y, y+z), "W": max(-y, 0, z), "A": max(-y-z, -z, 0)}
                        outcomes = {k: action(tuple(s), values) for k, s in judges.items()}
                        sequence += outcomes["g5"]
                        outcomes.update({"reject": "R", "accept": "A",
                                         "continue": "R" if outcomes["g5"] == "R" else "A"})
                        for k, a in outcomes.items():
                            totals[k] += cost[a]
                            detail = stats.setdefault(k, Counter())
                            detail[a] += 1
                            detail["positive_regret"] += int(cost[a] > 0)
                            detail["terminal_error"] += int((a == "A" and z < 0) or (a != "A" and z > 0))
                            detail["changed_"+outcomes["fixed"]] += int(a != outcomes["fixed"])
                            if a == "W":
                                for field, ok in (("helped", z < 0), ("tied", z == 0), ("harmed", z > 0)):
                                    detail[field] += int(ok)
            words[p].append(sequence)
            for k, total in totals.items():
                rows.setdefault(k, {}).setdefault(p, []).append(total)
    comparison = {}
    for p in PATHS:
        for k in rows:
            if k == "g5":
                continue
            if k.startswith("g"):
                i = int(k[1])
                name, target = f"{i}_{i+1}", f"g{i+1}"
            else:
                name, target = k, "g5"
            comparison.setdefault("supervisor_"+name, []).append(
                [a-b for a, b in zip(rows[k][p], rows[target][p])])
        comparison.setdefault("supervisor_1_5", []).append(
            [sum(comparison[f"supervisor_{i}_{i+1}"][-1][j] for i in range(1, 5)) for j in range(n)])
    return (dict(unit=1013760000, sets=n, unused=r["groups"]%6, regret=rows, choices=words,
                 support=support_oracle(r),
                 actions={k: dict(x) for k, x in stats.items()}, verified=12*176*n*8), comparison)


class CheckLineageEffects(TestCase):
    @classmethod
    def setUpClass(cls):
        ranking, ledger = synthetic()
        supervision, comparisons = supervisor_oracle(ranking, ledger)
        cls.inputs = (ranking, supervision, ledger, ranking_oracle(ranking), comparisons)

    def test_primary_order_all_matrices(self):
        snapshot = deepcopy(self.inputs)
        result = check.verify(*self.inputs)
        self.assertEqual(result["offers"], 192)
        self.assertEqual(result["offers_per_path"], 176)
        self.assertEqual(result["ranking_cells"], 31*12*61)
        self.assertEqual(result["supervision_cells"], 11*12*10)
        self.assertEqual(result["supervision_decisions"], 11*176*12*10)
        self.assertEqual(result["unused"], 1)
        self.assertTrue(self.inputs[1]["support"]["eligible"])
        self.assertEqual(self.inputs, snapshot)

    def test_tail_only_affects_ranking(self):
        ranking, supervision, ledger, _, controls = deepcopy(self.inputs)
        ranking["offered"]["adaptive"]["1"][4][-1] += 4
        check.verify(ranking, supervision, ledger, ranking_oracle(ranking), controls)

    def test_supervision_corruption(self):
        for message, alter in (
            ("regret", lambda s: s["regret"]["g1"]["12"].__setitem__(2, -1)),
            ("choices", lambda s: s["choices"]["2"].__setitem__(2, "W"*176)),
            ("actions", lambda s: s["actions"]["continue"].update(W=1)),
            ("support", lambda s: s["support"]["branches"]["R"]["1"].update(paths=99)),
        ):
            with self.subTest(message=message):
                args = deepcopy(self.inputs)
                alter(args[1])
                with self.assertRaisesRegex(ValueError, message):
                    check.verify(*args)
        args = deepcopy(self.inputs)
        args[4]["supervisor_continue"][0][1] += 1
        with self.assertRaisesRegex(ValueError, "Supervisor contrasts"):
            check.verify(*args)

    def test_wrong_scale_pairing_and_fallback(self):
        for change in (
            lambda a: a[1].update(unit=253440000),
            lambda a: a[1].update(unused=0),
            lambda a: a[0]["credit"]["fixed"]["1"][2].pop(),
            lambda a: a[0]["offered"]["mixed"]["11"][3].__setitem__(4, 4),
            lambda a: a[0]["common"]["3"][1].__setitem__(0, True),
            lambda a: a[2]["histories"]["1-blind"][-1]["retained"].update(gate=[0, -1, 0]),
            lambda a: a[3].pop("proposal_g3"),
            lambda a: a[3]["memory_1_5"][4].__setitem__(8, False),
            lambda a: a[3]["vs_fixed"][10].__setitem__(44, 100000),
        ):
            args = deepcopy(self.inputs)
            change(args)
            with self.assertRaises(ValueError):
                check.verify(*args)

    def test_fixed_gate_boundary_and_signed_mad(self):
        for spec in (*GATES, (-100, 0, 100), (100, 50, -100)):
            for values in CASES:
                a, b, c, d = values[:4]
                self.assertEqual(check._decide(spec, a+b, abs(a-b), c+d, abs(c-d)), action(spec, values))
