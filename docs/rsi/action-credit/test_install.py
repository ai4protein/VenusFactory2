"""In-memory controls for the receipt audit. No model or study directory access."""
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
from hashlib import sha256
import unittest

import bank
import check_install as c

START = "2026-01-01T00:00:00+00:00"
ROOT_RULE = c.canonical(c.ac.parse(c.ac.SIGNED))


def mock_batch(index, groups):
    rows, outcomes = [], {}
    for group in groups:
        journals = tuple(f"{group}.{j}" for j in range(6))
        for source in range(3):
            for i in range(1+source):
                name = f"{index}-{source}-{i}"
                key = f"{group}/{name}"
                row = c.ac.r.Offer(key, f"{index}-{source}", name, journals,
                                   (5+i, 3+i), (50+i, 13*i))
                rows.append(row)
                outcomes[key] = (10*i+group, -20)
    return bank.Batch(tuple(rows), outcomes)


def fixtures(*, accept=False):
    """Either tie throughout or make identity outperform the initial rule."""
    def batch(index, groups):
        data = mock_batch(index, groups)
        if index == 0 and min(groups) >= 5 and accept:
            # The signed update refuses all scored cases after this adverse fit.
            return bank.Batch(tuple(replace(x, b=(-10000, -10000)) for x in data.offers),
                              data.outcomes)
        return data

    change = c.canonical(c.ac.parse(c.ac.IDENTITY)) if accept else ROOT_RULE
    reply = c.canonical(dict(hypothesis="test", rationale="test", falsifier="test", program=change))
    incumbent = {}
    plan = dict(seed="5"*64, development={}, time=START)
    ledger = dict(lines={}, changes=[], orders=[], usage={})
    records = {}
    arms = [*c.MAIN, *c.EXTRA]
    summaries = {"linked": [], "sham": []}
    head = (c.HERE/"instruction.txt").read_text(encoding="utf-8")
    for g in range(1, 6):
        previous = incumbent.copy()
        data = mock_batch(0, [g-1])
        real = bank.evidence("original", data, "linked")
        sham = real if g == 1 else bank.evidence("original", data, "reassigned")
        moved = sum(x.c != y.c for x, y in zip(real, sham, strict=True))
        summaries["linked"].append(bank.notes(real))
        summaries["sham"].append(bank.notes(sham))
        ledger["changes"].append(dict(moved=moved, summary_changed=bank.notes(real) != bank.notes(sham),
                                      identical_prompt=[summaries["linked"] == summaries["sham"]]*4))
        order = []
        for i in range(4):
            for arm in (arms if g == 5 else c.MAIN):
                slot = f"g{g}-p{i}-" + ("common" if g == 1 else arm)
                notes = summaries["sham" if arm == "sham" else "linked"]
                parent = (ROOT_RULE if arm in ("restart", "resetdraw")
                          else previous.get((i, "inherit" if arm == "repeat" else arm), ROOT_RULE))
                text = head+"\nPrior updater\n"+parent+"\nReference batches\n"+c.canonical(notes)
                timeout = slot == "g1-p0-common"
                invalid = slot == "g2-p2-sham"
                row = dict(id=slot, started=START, finished=START, seconds=0,
                           requested="gpt-6.3-astra", effort="ultra", actual_model=None,
                           prompt=text, prompt_sha256=sha256(text.encode()).hexdigest())
                if timeout:
                    row.update(error="timeout", raw=None)
                else:
                    raw = "{}" if invalid else reply
                    row.update(raw=raw, answer_sha256=sha256(raw.encode()).hexdigest(), exit=0,
                               total_tokens=20, input_tokens=15, output_tokens=5, cached_input_tokens=6)
                if slot not in records:
                    order.append(slot)
                records[slot] = row
                metering = {k: row.get(k) for k in c.TOKENS + c.METADATA}
                metering["error"] = "invalid_formula" if invalid else row.get("error")
                ledger["usage"][slot] = metering
                failed = timeout or invalid
                action, details = None, None
                if not failed and arm in c.MAIN:
                    action = "R" if parent == change else "A"
                    advantages = [Fraction(42+j, 400000) if action == "A" else Fraction()
                                  for j in range(6+4*g, 10+4*g)]
                    details = dict(periods=list(map(str, advantages)), terminal_wrong=False,
                                   realized=str(sum(advantages[2:])/2), regret="0")
                incumbent[i, arm] = change if action == "A" else parent
                ledger["lines"].setdefault(f"{i}-{arm}", []).append(
                    dict(slot=slot, generation=g, parent=parent, installed=incumbent[i, arm],
                         submitted=None if failed else change, vote=action, audit=details))
        ledger["orders"].append(sorted(order, key=lambda k: sha256((plan["seed"]+k).encode()).digest()))
    return plan, ledger, records, batch, {}


class InstallCheck(unittest.TestCase):
    def test_decisions(self):
        for delta, vote, value, regret in [
            ((1, -1, 4, 1), "R", "0", "5/2"),
            ((1, 0, -1, 4), "W", "-1/2", "2"),
            ((2, 0, -1, -4), "A", "-5/2", "5/2"),
            ((2, 0, 1, -1), "A", "0", "1/2"),
        ]:
            action, audit = c.decide(list(map(Fraction, delta)))
            self.assertEqual((action, audit["realized"], audit["regret"]), (vote, value, regret))

    def test_different_source_sizes(self):
        scores = c.four_periods(mock_batch, 1)
        # Equal source means of B+C over one, two and three offers.
        expected = [Fraction(30+group+12, 400000) for group in range(10, 14)]
        self.assertEqual(scores(c.ac.IDENTITY), expected)

    def test_replay(self):
        audit = c.reconstruct(*fixtures())
        self.assertEqual(audit["physical"]["requests"], 60)
        self.assertEqual(audit["physical"]["total_tokens"], dict(known=1180, unknown=1))
        self.assertEqual(audit["physical"]["errors"], {"timeout": 1, "invalid_formula": 1})
        self.assertEqual(sum(v["requests"] for v in audit["attributed"].values()), 68)
        self.assertEqual(audit["votes"]["sham"], {"failed": 2, "R": 18})

    def test_replacement_and_restart(self):
        audit = c.reconstruct(*fixtures(accept=True))
        self.assertEqual(audit["votes"]["inherit"], {"failed": 1, "A": 4, "R": 15})
        self.assertEqual(audit["votes"]["restart"], {"failed": 1, "A": 19})

    def test_disagreements(self):
        base = fixtures()
        for key, i, field in [("0-inherit", 0, "installed"), ("0-repeat", 0, "slot"),
                              ("1-restart", 2, "parent"), ("2-sham", 1, "vote")]:
            with self.subTest(key=key):
                args = deepcopy(base)
                args[1]["lines"][key][i][field] = "changed"
                self.assertRaises(ValueError, c.reconstruct, *args)
        for what, new in [("actual_model", "other"), ("cached_input_tokens", 99),
                          ("total_tokens", None), ("prompt", "tampered")]:
            with self.subTest(field=what):
                args = deepcopy(base)
                args[2]["g1-p1-common"][what] = new
                self.assertRaises(ValueError, c.reconstruct, *args)
