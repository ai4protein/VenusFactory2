"""Compute the offline actions from released observations. Never receives a test answer."""

from dataclasses import astuple
from functools import lru_cache

from feasibility import setup
from succession import GOVERNORS, Review, apply_gate, common, dossiers, drafts, evidence, govern
from transport import digest, need
from trial import (
    ACTION,
    INITIAL,
    UNSEEN,
    Lineage,
    Memory,
    Program,
    cycle,
    observe,
    predict,
    prepare,
    trials,
)
from valuation import GAP, SLOTS
from write_rules import program

PATHS = (*GOVERNORS, "suppressed")
SCENARIOS = ("adapted", "cold", "rotated", "approval")
CHECKS = (
    "reused",
    "recent",
    "other",
    "novel",
    "novel_cold",
    "novel_rotated",
    "reverse",
    "reverse_cold",
    "reverse_rotated",
    "stale_approval",
)
ALL = (*SCENARIOS, *CHECKS)


def compact(data, order):
    need(set(data) == set(order))
    saved = ["".join(str(x) for x in data[j]) for j in order]
    need(all(len(s) == SLOTS and not (set(s) - set("012")) for s in saved))
    return saved


def restore(data, order):
    need(len(order) == len(data) == len(set(order)))
    result = {j: tuple(int(k) for k in s) for j, s in zip(order, data, strict=True)}
    need(compact(result, order) == data)
    return result


def suppress(unit, proposals, cards):
    """Keep the incumbent's actual rule and full view. Suppress only the restoration action."""
    stack = Lineage.start(INITIAL)
    out = []
    for proposal in proposals:
        q = evidence(unit, stack, proposal, cards, "active")
        new, status, scores = stack.consider(proposal, q)
        if scores is not None and len(scores) == 3:
            scores = (*scores[:2], None)
            if status == "restore":
                legal = scores[1] is not None and scores[1] > 0
                status = ACTION[int(legal)]
                versions = stack.versions + (((stack.turn + 1, proposal),) if legal else ())
                new = Lineage(versions, stack.turn + 1, unit)
        prior = stack.previous
        out.append(
            Review(
                stack.current[0], None if prior is None else prior[0], status, new.current[0], scores
            )
        )
        stack = new
    return tuple(out)


def timelines(ids, proposals, cards):
    output = {name: [] for name in PATHS}
    order = cycle(ids)
    for j in ids:
        items = tuple(d[j] for d in cards)
        for name in PATHS:
            if name == "suppressed":
                records = suppress(j, proposals, items)
            else:
                donor = tuple(d[order[j]] for d in cards) if name == "other" else None
                records = govern(j, proposals, items, name, donor)
            output[name].append([astuple(v) for v in records])
    return output


def adaptation(program, training, drop=None, match=None):
    """Ablate on-support mistakes of one role or the same counts in hash order per batch."""
    need(drop is None or (type(drop) is int and drop in range(3)))
    need(match is None or (drop is None and len(match) == 4))
    state = Memory(program)
    edits = []
    for b, (qs, true, _) in enumerate(training.batches):
        choices = state.decide(qs)
        if match is not None:
            n = match[b]
            need(type(n) is int and 0 <= n <= len(qs))

            def key(i):
                return digest(f"citation-omit-1/{b}/{qs[i].unit}/{qs[i].slot}".encode())

            skip = set(sorted(range(len(qs)), key=key)[:n])
        else:
            skip = {
                i
                for i, (d, y) in enumerate(zip(choices, true, strict=True))
                if d.action == drop and max(y) - y[d.action] >= GAP
            }
        keep = tuple(i for i in range(len(qs)) if i not in skip)
        edits.append(dict(actions="".join(str(d.action) for d in choices), omit=sorted(skip)))
        if keep:
            state = state.learn(tuple(choices[i] for i in keep), tuple(true[i] for i in keep))
    return state, edits


def changes(old, new, lever):
    modified = new.export()
    modified[lever] = old.export()[lever]
    return Program(modified)


class World:
    def __init__(self, data, groups):
        self.order = tuple(groups["target"])
        need(set(data) == {"mrr", "reverse"})
        need(all(len(metric[j]) == 3 for metric in data.values() for j in self.order))
        support = groups["support"]
        self.env = setup(data["mrr"], support, self.order, gate_slate=UNSEEN)
        obs = self.env.observed
        self.alt = prepare(data["reverse"], support)
        self.trials = {
            "adapted": self.env.questions,
            "novel": trials(obs, slate=UNSEEN),
            "reverse": trials(observe(data["reverse"], self.order)),
        }
        self.trials.update({k: trials(obs, k) for k in ("reused", "recent", "other")})
        self.probes = common(self.env.questions, self.env.bank, obs, UNSEEN, "stale")
        self.policy = lru_cache(maxsize=8)(self._policy)
        self.cards = lru_cache(maxsize=8)(self._cards)

    def base(self):
        return dict(
            order=list(self.order),
            selectors={k: compact(x, self.order) for k, x in self.env.bank.items()},
            root=self.policy(INITIAL),
        )

    def _policy(self, p):
        empty = Memory(p)
        fit = self.env.practice.adapt(p, "aligned")
        moved = self.env.practice.adapt(p, "rotated")
        reverse = self.alt.adapt(p, "aligned")
        rotated = self.alt.adapt(p, "rotated")
        out = {}
        for label in ALL:
            if label in ("approval", "stale_approval"):
                events = self.env.probes if label == "approval" else self.probes
                decisions = apply_gate(p, events)
            else:
                key = label.split("_")[0]
                if key in ("cold", "rotated"):
                    key = "adapted"
                if label.endswith("cold"):
                    state = empty
                elif label.endswith("rotated"):
                    state = rotated if key == "reverse" else moved
                else:
                    state = reverse if key == "reverse" else fit
                decisions = predict(state, self.trials[key])
            out[label] = compact(decisions, self.order)
        return out

    def simple(self, p, what):
        out = {}
        for name in what:
            if name == "approval":
                picks = apply_gate(p, self.env.probes)
            else:
                need(name in ("adapted", "cold"))
                state = Memory(p) if name == "cold" else self.env.practice.adapt(p, "aligned")
                picks = predict(state, self.env.questions)
            out[name] = compact(picks, self.order)
        return out

    def _cards(self, p):
        decisions = restore(self.policy(p)["adapted"], self.order)
        return dossiers(self.env.questions, decisions, self.env.observed)

    def drop(self, p):
        results = {}
        for role, k in enumerate(ACTION):
            left, changeset = adaptation(p, self.env.practice, drop=role)
            counts = [len(row["omit"]) for row in changeset]
            right, masked = adaptation(p, self.env.practice, match=counts)

            def report(state, trace):
                actions = compact(predict(state, self.env.questions), self.order)
                return dict(actions=actions, practice=trace)

            results[k] = dict(error=report(left, changeset), matched_count=report(right, masked))
        return results

    def trajectory(self, history):
        need(len(history) == 4)
        proposals = tuple(program(o) for o in history)
        versions = drafts(proposals)
        scores = [self.policy(v) for v in versions]
        cards = [self.cards(v) for v in versions]
        active = timelines(self.order, proposals, cards)
        # Mix just the three learning expressions and the method choice. Approval is irrelevant here.
        swaps = [changes(versions[a], versions[b], "choose") for a, b in ((3, 2), (2, 3))]
        g3 = [self.simple(v, ("adapted",))["adapted"] for v in swaps]
        reset = []
        for g, offer in enumerate(history, 1):
            if offer is None:
                reset.append(None)
                continue
            p = changes(versions[g - 1], versions[g], offer["lever"])
            wanted = ("adapted", "cold", "approval")
            if p in versions:
                reset.append({k: scores[versions.index(p)][k] for k in wanted})
            else:
                reset.append(self.simple(p, wanted))
        return dict(
            checkpoints=scores[1:],
            paths=active,
            reset=reset,
            swap=g3,
            omissions=self.drop(versions[4]),
        )
