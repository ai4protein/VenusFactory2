"""Independent advancement checks from one task's eight recorded streams.

Only raw hits and observed probe outcomes enter the checks. No rounded
estimates, bootstrap limits, or previously computed flags are used.
"""

from collections import Counter


_DIRECT = tuple(f"direct{i}" for i in range(7))
_SHIFT = tuple(f"shift{i}" for i in range(1, 8))
_LOCAL = ("generate", "approve")
_REFERENCES = ("unconditional", "generate", "approve", "no_return",
               "rotate", "drop_errors", "supervised")


def _training(rows):
    # Collapse repeated events to presence within this one stream.
    events = set()
    for i, row in enumerate(rows):
        if not row["probe"]:
            continue
        outcome = row["result"]
        if outcome not in (-1, 0, 1):
            raise ValueError("Missing or invalid comparison on a probe")
        action = row["choice"]
        signed = -outcome if action == "H" else outcome
        if signed > 0:
            events.add((action, "success"))
        if signed < 0 and i + 1 < len(rows):
            events.add((action, "error"))
    return events


def _scores(stream, terminal):
    challenge = stream["challenge"]
    last = challenge["4"]
    size = len(last["full"])
    hits = Counter()

    def total(rows):
        if len(rows) != size:
            raise ValueError("Unequal assessment schedules")
        if terminal:
            return sum(r["app"] for r in rows[1::2])
        return sum(r["paid"] for r in rows)

    # Restart pairing at the beginning of each stream, even after odd tails.
    hits["pools"] = size // 2 if terminal else size
    for g in range(5):
        hits[g] = total(challenge[str(g)]["full"])
    for arm in (*_DIRECT, *_SHIFT, *_REFERENCES):
        hits[arm] = total(last[arm])
    if terminal:
        for row in last["full"][1::2]:
            for key in _LOCAL:
                alternative = row["local"][key]
                hits["local_" + key] += alternative["app"]
                hits["changed_" + key] += int(alternative["applied"] != row["applied"])
    return hits


def _challenge(hits):
    current = hits[4]
    target = max(hits[0], *(hits[k] for k in _DIRECT))
    # 0.02 is inclusive against G0 and the best fixed ranking.
    return (hits["pools"] > 0 and 50 * (current - target) >= hits["pools"]
            and all(current > hits[k] for k in _REFERENCES)
            and len(_SHIFT) * current > sum(hits[k] for k in _SHIFT))


def _continuation(streams):
    sums = Counter()
    for stream in streams:
        live = stream["live"]
        for arm in ("full", "cold", *_DIRECT):
            if len(live[arm]) != len(live["full"]):
                raise ValueError("Unequal continuation schedules")
            sums[arm] += sum(row["paid"] for row in live[arm])
    return sums["full"] > max(sums[k] for k in ("cold", *_DIRECT))


def tally(streams):
    """Return the four feasibility flags for one task, with eight streams."""
    if len(streams) != 8:
        raise ValueError("Eight streams required")
    presence = Counter()
    for stream in streams:
        presence.update(_training(stream["training"]))
    coverage = all(presence[a, event] >= 4 for a in ("H", "A", "R")
                   for event in ("success", "error"))
    challenge = late = True
    for terminal in (False, True):
        parts = [_scores(stream, terminal) for stream in streams]
        totals = Counter()
        for part in parts:
            totals.update(part)
        challenge &= _challenge(totals)
        # The common G0 term cancels in the two checkpoint averages.
        late &= totals[3] + totals[4] > totals[1] + totals[2]
        late &= all(totals[4] - part[4] > totals[0] - part[0] for part in parts)
        if terminal:
            for arm in _LOCAL:
                key = "changed_" + arm
                coverage &= totals[key] >= 4 and sum(p[key] > 0 for p in parts) >= 3
                challenge &= totals[4] > totals["local_" + arm]
    return dict(coverage=coverage, challenge=challenge, late=late,
                continuation=_continuation(streams))
