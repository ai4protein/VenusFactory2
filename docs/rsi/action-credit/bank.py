"""Disjoint slices of archived development observations. No new outcomes."""
from dataclasses import dataclass
from hashlib import sha256
from itertools import combinations
from pathlib import Path
import sys

import numpy as np

import audit_cost
from agent.scientist.evidence_lab import action_credit as ac
from scripts.evidence_lab.run_feedback import check

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "reset-study"))
import precision as p  # noqa: E402


@dataclass(frozen=True)
class Batch:
    offers: tuple
    outcomes: dict


def inspect(matrix):
    a, b, c = matrix.reshape(-1, 3, 2).sum(axis=-1).T
    keep = (a+b) > 0
    actions = np.where(a > 0, np.where(keep, "A", "W"), "R")
    wrong = np.where(actions == "A", c < 0, c > 0)
    terms = ac.costs(actions, b, c, keep)
    entry = terms["missed"] + terms["harmful"]
    cont = terms["premature"] + terms["kept_loss"]
    loss = entry+cont
    expected = np.maximum(0, np.maximum(b, b+c)) - (actions != "R")*b - (actions == "A")*c
    check(np.array_equal(expected, loss), "Cost mismatch")
    report = {}
    for label in "RWA":
        m = actions == label

        def total(values):
            return int(values[m].sum())

        row = dict(count=int(m.sum()), terminal_sign=total(wrong), positive_regret=total(loss > 0),
                   terminal_wrong_no_regret=total(wrong & (loss == 0)),
                   terminal_right_with_regret=total(~wrong & (loss > 0)),
                   oracle_entry=total(entry), continuation=total(cont), total=total(loss))
        if label == "R":
            helpful = terms["entry_value"] > 0
            row.update(helpful_trial=total(helpful), trial_disagrees=total(helpful != wrong))
        report[label] = row
    check(report == audit_cost.compute(), "Scalar audit discrepancy")
    return report


def load():
    seed, matrix, names, blocks, provenance = p.archival()
    check(provenance["values_sha256"] == audit_cost.MATRIX_SHA256, "Development matrix")
    prior = p.o.read("sealed.json", p.SEAL)
    records = p.o.read("ledger.json", prior["ledger.json"])["history"]
    rounds, counts = p.o.offers(records, p.o.layout(seed)[0])
    raw = sum(rounds, [])
    check(names == [item[0] for item in raw], "Offer order")
    order = sum((b[0] for b in blocks.values()), [])
    banks = [tuple(order[i:i+3]) for i in range(0, 12, 3)]
    ids = {k: [i for i, row in enumerate(raw) if row[1] == k] for k in order}
    programs = [{p.o.wire(x) for _, k, a, b in raw if k in bank for x in (a, b)} for bank in banks]
    check(len(set(order)) == 12 and all(ids.values()), "Sources")
    check(not any(x & y for x, y in combinations(programs, 2)), "Shared program")
    report = dict(matrix=provenance["values_sha256"], offers=counts,
                  banks=banks, per_source=[len(ids[k]) for k in order],
                  attribution=inspect(matrix))

    def batch(bank, groups):
        allowed = (range(10), range(10, 30), range(30, 40), range(40, 60))
        check(type(bank) is int and 0 <= bank < 4, "Unknown bank")
        offers, outcomes = [], {}
        for group in groups:
            check(group in allowed[bank], "Crossed journal groups")
            journals = tuple(str(group*6+i) for i in range(6))
            for source in banks[bank]:
                for i in ids[source]:
                    a, b, c = matrix[group, i].reshape(3, 2).tolist()
                    key = f"{group}/{names[i]}"
                    offers.append(ac.r.Offer(key, str(source), names[i], journals, tuple(a), tuple(b)))
                    outcomes[key] = tuple(c)
        check(offers and len(offers) == len(outcomes), "Empty or repeated entries")
        return Batch(tuple(offers), outcomes)

    return batch, report


def evidence(parent, data, mode):
    if mode == "absent":
        return None
    original = ac.history(parent, data.offers, data.outcomes)
    if mode == "linked":
        return original
    check(mode == "reassigned", "Unknown mode")
    strata = {}
    for r in original:
        strata.setdefault((r.offer.source, r.offer.journals, r.action), []).append(r.offer.key)
    moved = {}
    for keys in strata.values():
        keys.sort(key=lambda k: sha256(("action-credit-v1/" + k).encode()).digest())
        for a, b in zip(keys, keys[1:]+keys[:1], strict=True):
            moved[a] = data.outcomes[b]
    return ac.history(parent, data.offers, moved)


def notes(records):
    """Numerical summaries only. No paper or proposing lineage identity."""
    cells = {}
    for x in records:
        a, b, c = sum(x.offer.a), sum(x.offer.b), sum(x.c)
        key = (x.action, int(abs(a) > abs(x.offer.a[0]-x.offer.a[1])),
               int(b > 0), int(abs(b) > abs(x.offer.b[0]-x.offer.b[1])))
        q = b+max(0, c)
        cells.setdefault(key, []).append([
            a, b, c, b+c*(a+b > 0), max(q, 0) if x.action == "R" else max(-q, 0),
            max(-c, 0) if x.action == "A" else max(c, 0) if x.action == "W" else 0,
            max(-c, 0) if x.action == "A" else max(c, 0)])
    return [[*key, len(rows), *np.round(np.mean(rows, axis=0)/200_000, 4).tolist()]
            for key, rows in sorted(cells.items())]


def scores(actions, data):
    """Equal weight per source in each successive journal group."""
    units = {}
    for o, vote in zip(data.offers, actions, strict=True):
        u = sum(o.b)*(vote != "R") + sum(data.outcomes[o.key])*(vote == "A")
        units.setdefault(o.journals, {}).setdefault(o.source, []).append(u)
    return units
