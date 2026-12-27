"""Constructed upper offers with no files, labels, or writer calls."""
from copy import deepcopy
from random import Random
from unittest import TestCase

from agent.scientist.evidence_lab.sequential_review import Comparison, Ledger, Policy
import learning as l
import upper_review as u


U = l.UNIT
ARMS = ("linked", "concealed", "reassigned", "fresh")
S = l.START
A = dict(S, cuts=[2, 1, 1], penalty=[100]*3)
B = dict(S, update=1)
NONE = dict(actual=None, fixed=None, adaptive=None)


def detail(prefix, votes, costs=(0,)*6, cuts=(0,)*3):
    action = votes.index(False) if False in votes else 3
    return dict(prefix=[v*U for v in prefix], votes=list(votes), cuts=list(cuts),
                action=action, costs=[c*U for c in costs], realized=sum(prefix[1:action+1])*U)


def row(parent, program, upper=None, status="offered"):
    chosen = program if upper and upper["action"] == 3 else parent
    return dict(program=program, parent=l.fingerprint(parent), status=status,
                installed=l.fingerprint(chosen), upper=upper)


def record(g, lines, paths, r=1):
    empty = row(S, S, status="duplicate" if r else "incomplete")
    rows = {a: [deepcopy(lines.get((a, i), empty)) for i in range(6)] for a in ARMS}
    lower = {l.fingerprint(p): [dict(realized=v*U) for v in amounts] for p, amounts in paths}
    return dict(generation=g, panel=str(2010+2*g), blocks=[{} for _ in range(16*r)],
                fitted={}, decisions=rows, paths=lower)


def first():
    # Two episodes per observation. Each episode includes a neutral block.
    entry = row(S, A, detail([4]*4, [True]*3))
    return record(1, {(a, 0): entry for a in ARMS},
                  [(S, [4, -4]*4), (A, [15, 17]*4)], r=2)


class Replay(TestCase):
    def test_accepted_prior_and_identical_control_offers(self):
        g1 = first()
        prefix = [1, 4, 2, 3]
        actual = detail(prefix, [False, True, True], [9, 0, 0, 0, 0, 0], [2*U, 2*U, 3*U])
        control = detail(prefix, [True]*3)
        g2 = record(2, {(a, 0): row(A, B, actual) for a in ARMS},
                    [(S, [0]*4), (A, [-4]*4), (B, [0, 12, 4, 8])])
        # A remains installed despite both controls accepting B.
        g3 = deepcopy(g2)
        g3.update(generation=3, panel="2016")
        history = [g1, g2, g3]
        original = deepcopy(history)
        answers = u.replay(history)
        self.assertEqual(history, original)
        self.assertEqual(answers[:1], u.replay([g1]))
        self.assertEqual(answers[0]["linked"][0]["actual"]["prefix"], [4*U]*4)
        for result in answers[1:]:
            self.assertEqual(result["linked"][0], dict(actual=actual, fixed=control,
                                                       adaptive=control))
        self.assertEqual(u.replay([]), [])

    def test_refused_evidence_then_gaps_and_different_arms(self):
        x = [-1, 3, 2, 1]
        refused = detail(x, [False, True, True], [6, 0, 0, 0, 0, 0])
        accepted = detail(x, [True]*3, cuts=[-U-1, 0, 0])
        paths = [(S, [0]*4), (B, [-4, 12, 8, 4])]
        g1 = record(1, {(a, 0): row(S, B, refused) for a in ARMS}, paths)
        g2 = record(2, {("linked", 0): row(S, None, status="missing")}, paths[:1])
        g3 = record(3, {("linked", 0): row(S, B, status="incomplete")}, [], 0)
        g4 = record(4, {("linked", 0): row(S, B, accepted),
                        ("linked", 1): row(S, B, refused)}, paths)
        g5 = record(5, {("linked", 0): row(B, None, status="missing"),
                        ("fresh", 0): row(S, B, accepted)}, paths)
        out = u.replay([g1, g2, g3, g4, g5])
        for index in (1, 2, 4):
            self.assertEqual(out[index]["linked"][0], NONE)
        self.assertEqual(out[3]["linked"][0], dict(actual=accepted, fixed=refused,
                                                   adaptive=accepted))
        self.assertEqual(out[3]["linked"][1]["adaptive"], refused)
        self.assertEqual(out[3]["fresh"][0], NONE)
        self.assertEqual(out[4]["fresh"][0]["actual"], accepted)

    def test_reject_tampered_reports_and_schedules(self):
        for field, value in (("parent", "bad"), ("installed", "bad"),
                             ("status", "duplicate"), ("upper", None)):
            rec = first()
            rec["decisions"]["fresh"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                u.replay([rec])
        for field, value in (("generation", 2), ("panel", "2020"), ("blocks", []),
                             ("blocks", [{}]*16), ("paths", {})):
            with self.subTest(field=field), self.assertRaises(ValueError):
                u.replay([dict(first(), **{field: value})])
        rec = first()
        rec["decisions"]["linked"][0]["upper"]["votes"][1] = 1
        with self.assertRaisesRegex(ValueError, "upper decision"):
            u.replay([rec])
        rec = first()
        rec["paths"][l.fingerprint(A)][3]["realized"] += 1
        with self.assertRaisesRegex(ValueError, "fractional"):
            u.replay([rec])

    def test_agreement_with_ledger_on_signed_votes_and_replacements(self):
        rng = Random(138)
        actions = set()
        for _ in range(60):
            book = Ledger()
            past = ()
            for i in range(5):
                x = tuple(rng.randint(-3, 3)*U for _ in range(4))
                key = Comparison(f"{i:064x}", "a"*64, "b"*64)
                result = u._judge(u._refit(book.prior, past), x)
                book = book.start(key, x[0])
                for step, v in zip(("trial", "monitor", "follow_up"), x[1:], strict=True):
                    book = book.observe(key, step, v)
                last = book.completed[-1]
                action = ("refuse", "withdraw", "restore", "retain").index(last.review.action)
                actions.add(action)
                self.assertEqual(result, dict(prefix=list(x), votes=list(last.review.votes),
                                             cuts=list(last.review.policy.cuts), action=action,
                                             costs=list(last.losses.values()), realized=last.realized))
                if action == 3:
                    policy = Policy(weights=((-2,), (1, -1), (0, -1, 2)),
                                    cuts=(U, -U, 0), penalty=(0, 1, 2))
                    book = book.revise(policy, learn=True)
                past += (x,)
        self.assertEqual(actions, set(range(4)))
