"""Synthetic complete schedule with hand-specified errors and interventions."""

from fractions import Fraction as Q
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from itertools import product
import json
from pathlib import Path
import unittest


_spec = spec_from_file_location("_path_checker", Path(__file__).with_name("verify_paths.py"))
_checker = module_from_spec(_spec)
_spec.loader.exec_module(_checker)


def fixture():
    bank = {}

    def save(s, e, g):
        code = dict(sample=s, edit=e, gate=g)
        name = sha256(json.dumps(code, separators=(",", ":"), sort_keys=True).encode()).hexdigest()
        bank[name] = code
        return name

    def mix(a, b):
        return ["add", ["mul", 0.5, a], ["mul", 0.5, b]]

    deep = 4
    for _ in range(7):
        deep = ["abs", deep]
    root, a, b, c = save(1, 1, 1), save(2, 2, 2), save(3, 3, 3), save(4, 4, deep)
    plan = [root, a, b, c, root]
    # A depth-eight gate must be grafted instead of mixed. The other
    # intervention uses a 2/3 weight, rounded separately in millionths.
    repair_b = save(mix(3, 2), 3, 3)
    repair_c = save(4, mix(4, 2), 2)
    repair_root = save(["add", ["mul", 0.333333, 1], ["mul", 0.666667, 2]], 1, 1)
    records = []

    def emit(block, line, step, kind, arm, stack, prior=-1, shift=0):
        offer = plan[step]
        generation = arm in ("both", "generate", "disabled")
        approval = arm in ("both", "approve", "disabled")
        offset = {}
        # These are the only three nonzero errors reaching the next round.
        if kind == "live" and (block, step) == (1, 2):
            if generation:
                offer = repair_b
            offset = {root: Q(-1, 2)}
        if kind == "fork" and (block+shift) % 13 == 0 and step == 3 and prior in (1, 2):
            if generation:
                offer = repair_c
            offset = {b if prior == 1 else root: Q(-1, 2), a: Q(1, 2), repair_c: Q(1, 6)}
        if kind == "fork" and (block+shift) % 13 == 2 and step == 4 and prior == 0:
            if generation:
                offer = repair_root
            offset = {b: -1, a: 1}
        menu = [stack[-1], offer if offer not in stack else None,
                stack[-2] if len(stack) > 1 else None]
        pilot, audit, vote, returns = [], [], [], {}
        for j, identity in enumerate(menu):
            if identity is None:
                pilot.append(None)
                audit.append(None)
                vote.append(None)
                continue
            p = int((block, step, identity) == (1, 3, root))
            # A pilot that favors rollback after live acceptance.
            pilot.append([str(p), "0", "0", "1/4"])
            vote.append(str(p + (offset.get(identity, 0) if approval else 0)))
            late = int((block, step, identity) == (0, 2, a))
            early = int((block, step, identity) == (1, 1, a))
            early += 2 * int((block, step, identity) == (2, 3, a))
            returns[j] = early + late
            audit.append([str(early), "0", str(late), "1/3"])
        if kind == "spine" or arm == "accept":
            pick = int(menu[1] is not None)
        elif arm in ("hold", "rollback"):
            pick = 0
        else:
            pick = max([j for j in returns if j != 2 or arm != "disabled"],
                       key=lambda j: Q(vote[j]))
        end = [stack, stack+[offer], stack[:-1]][pick]
        regret = max(returns.values()) - returns[pick]
        gap = max(0, returns[0]-returns[pick]) if pick else regret
        records.append(dict(b=block, l=line, g=step, kind=kind, arm=arm, prior=prior, shift=shift,
                            stack=stack, candidate=offer, fallback=int(offer == repair_c),
                            options=menu, pilot=pilot, audit=audit, vote=vote, choice=pick,
                            after=end, gap=str(gap), regret=str(regret)))
        return end

    for block, line in product(range(13), range(3)):
        for step in (1, 2, 3):
            emit(block, line, step, "spine", "assigned", plan[:step])
        for step, prior in product((3, 4), range(3)):
            prefix = plan[:step + (-1, 0, -2)[prior]]
            for arm in ("neither", "generate", "approve", "both"):
                for shift in range(13 if arm == "both" else 1):
                    emit(block, line, step, "fork", arm, prefix, prior, shift)
        for arm in ("neither", "generate", "approve", "both", "disabled", "hold", "accept", "rollback"):
            stack = [root]
            for step in range(1, 5):
                stack = emit(block, line, step, "live", arm, stack)
    return json.loads(json.dumps([bank, [plan]*3, records[::-1]]))


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank, cls.plan, cls.rows = fixture()

    def row(self, **kwargs):
        return next(i for i, row in enumerate(self.rows) if all(row[k] == v for k, v in kwargs.items()))

    def reject(self, index, **changes):
        altered = self.rows[:]
        altered[index] = dict(altered[index], **changes)
        with self.assertRaises(ValueError):
            _checker.validate(self.bank, self.plan, altered)

    def test_complete(self):
        self.assertEqual(len(self.rows), 5109)
        self.assertIs(_checker.validate(self.bank, self.plan, self.rows), True)
        for arm, action in (("both", 2), ("disabled", 0)):
            i = self.row(b=1, g=3, kind="live", arm=arm)
            self.assertEqual(self.rows[i]["choice"], action)
        i = self.row(kind="spine", b=2, g=3)
        self.assertEqual((self.rows[i]["gap"], self.rows[i]["regret"]), ("0", "2"))

    def test_missing_and_duplicate(self):
        with self.assertRaises(ValueError):
            _checker.validate(self.bank, self.plan, self.rows[:-1])
        with self.assertRaises(ValueError):
            _checker.validate(self.bank, self.plan, self.rows[1:]+[self.rows[1]])

    def test_stale_bank_key(self):
        bank = self.bank.copy()
        bank[self.plan[0][1]] = bank[self.plan[0][0]]
        with self.assertRaises(ValueError):
            _checker.validate(bank, self.plan, self.rows)

    def test_fork_uses_shifted_audit(self):
        i = self.row(b=12, l=0, g=3, prior=1, shift=1)
        self.assertEqual(self.rows[i]["fallback"], 1)
        self.reject(i, fallback=0)
        self.reject(i, candidate=self.plan[0][3])

    def test_spine_audit(self):
        i = self.row(kind="spine", b=0, g=2)
        self.reject(i, gap="0")
        self.reject(i, regret="0")

    def test_shared_outcome(self):
        i = self.row(b=0, l=1, kind="spine", g=1)
        values = self.rows[i]["audit"][:]
        values[0] = ["0", "0", "0", "2/3"]
        self.reject(i, audit=values)

    def test_no_omission_or_future_vote(self):
        i = self.row(kind="spine", b=0, g=2)
        self.reject(i, vote=["1", "0", "0"])
        self.reject(i, audit=[None]*3)
        self.reject(i, after=[self.plan[0][0]])


if __name__ == "__main__":
    unittest.main()
