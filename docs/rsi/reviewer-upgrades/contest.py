"""Freeze all reviewers, common challenges, native paths and independent follow-ups."""
from dataclasses import dataclass

from folds import AUDIT, SHRUNK, digest, need, pack
from pathways import INITIAL, Panel, trajectory, select, step, version
from check_path import verify
from menu import ARMS

MODES = ("native", "install", "audit", "shrunk")
ORDER = [(b, a) for b in range(8) for a in ARMS]
CODE = {"keep": "k", "install": "i", "restore": "r", "repeat": "t", "failed": "f"}
EXTERNAL = 84


@dataclass(frozen=True)
class Contest:
    # The review catalog indexes G0 and its predecessor first, then all drafts.
    drafts: tuple
    offers: tuple
    reviewers: tuple

    @classmethod
    def from_logs(cls, logs):
        lookup = {(r["block"], r["arm"], r["generation"]):r for r in logs}
        need(len(logs) == len(lookup) == 96)
        drafts, offers = [], []
        for b, a in ORDER:
            old = INITIAL
            for g in range(1, 5):
                record = lookup[b, a, g]
                draft = version(record["draft"])
                delivered = record["status"] == "valid"
                need(delivered or draft == old)
                drafts.append(draft)
                offers.append(draft if delivered else None)
                old = draft
        return cls(tuple(drafts), tuple(offers), (AUDIT, SHRUNK)+tuple(d.review for d in drafts))

    def external(self, b):
        return tuple(j for j in range(96) if j//12 != b)

    def available(self, j):
        v = self.offers[j]
        return v is not None and v.review not in (AUDIT, SHRUNK)

    def proposals(self, w):
        return self.offers[w*4:w*4+4]


def encode(moves):
    return "".join(CODE[m.status] for m in moves)


def decide(ledger, panel):
    actual = ["".join(map(str, panel.stats(r).actions)) for r in ledger.reviewers]
    challenges = [panel.external(v.review) if ledger.available(j) else None
                  for j, v in enumerate(ledger.offers)]
    paths = []
    for w, (b, a) in enumerate(ORDER):
        other = ledger.external(b)
        probes = tuple(ledger.offers[j] for j in other)
        offers = ledger.proposals(w)
        gates = (AUDIT,) + tuple(v.gate for v in ledger.drafts[w*4:w*4+4])
        shared = ["".join(str(select(gate, challenges[j])) if challenges[j] is not None
                          else "0" for j in other) for gate in gates]
        runs, follow = {}, None
        for mode in MODES:
            state, moves = trajectory(panel, offers, mode)
            runs[mode] = encode(moves)
            if mode == "native":
                # Every probe is evaluated on the identical state after G4.
                tests = [step(panel, state, v, 5)[1] for v in probes]
                verify(panel, offers, mode, moves, followups=tests, probes=probes)
                follow = encode(tests)
            else:
                verify(panel, offers, mode, moves)
        paths.append(dict(shared=shared, runs=runs, follow=follow))
    return dict(review=actual, paths=paths)


def plan(ledger, frames):
    need([len(f) for f in frames] == [112, 82])
    return dict(input_digest=digest(pack(frames)), periods=[
        [decide(ledger, Panel(j)) for j in data] for data in frames])
