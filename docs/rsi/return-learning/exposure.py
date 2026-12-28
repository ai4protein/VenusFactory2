"""Additional diagnostics for one 36-journal writer panel. Never gates dispatch.

The bucket is the earlier error type compatible with the target screen:
wrong for a default return, missed for a default refusal. An exposed target
has at least one such error among the six supports of its own group.

All flip sums compare overriding the default on exposed targets to leaving
it unchanged. Positive net means lower loss after flipping. Units are
1/43200 of a journal's mean Brier loss. For a panel-wide mean times 1000,
sum the two net values and multiply by 1000 / (43200 * 18).
"""


def _screen(row):
    if len(row) != 4 or any(type(k) is not int or not 0 <= k <= 3 for k in row):
        raise ValueError("Expected four integer counts from 0 to 3")
    x, y, t, z = row
    old = 24 * (x + 1)
    current = 15 * (x + y + 1)
    recent = 24 * (y + 1)
    # Brier ranking on a triplet is ranking by distance to its hit rate.
    b = min((current, recent), key=lambda p: abs(p - 40 * t))
    restore = abs(old - 40 * t) < abs(b - 40 * t)
    gain = 3 * (b - old) * (b + old - 80 * z)
    return ("wrong" if restore else "missed"), b != old, (-gain if restore else gain)


def exposure(data):
    """Count targets once per eligible history, irrespective of repeated errors."""
    if len(data) != 36:
        raise ValueError("Expected three groups of twelve journals")
    buckets = ("wrong", "missed")
    result = {key: dict(
        history_errors=0, history_groups=0, targets=0,
        exposed=0, exposed_groups=0,
        changeable=0, changeable_groups=0,
        nonzero=0, nonzero_groups=0,
        flip_helpful=0, flip_harmful=0, flip_saved=0, flip_cost=0, flip_net=0,
    ) for key in buckets}
    for start in (0, 12, 24):
        prior = set()
        for row in data[start:start + 6]:
            key, _, delta = _screen(row)
            if delta > 0:
                result[key]["history_errors"] += 1
                prior.add(key)
        for key in prior:
            result[key]["history_groups"] += 1

        groups = set()
        for row in data[start + 6:start + 12]:
            key, different, delta = _screen(row)
            counts = result[key]
            counts["targets"] += 1
            if key not in prior:
                continue
            for stage, ok in (("exposed", True), ("changeable", different),
                              ("nonzero", delta != 0)):
                if ok:
                    counts[stage] += 1
                    groups.add((key, stage))
            counts["flip_helpful"] += int(delta > 0)
            counts["flip_harmful"] += int(delta < 0)
            counts["flip_saved"] += max(delta, 0)
            counts["flip_cost"] += max(-delta, 0)
            counts["flip_net"] += delta
        for key, stage in groups:
            result[key][stage + "_groups"] += 1
    return result
