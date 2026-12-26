"""Post hoc, exact action reachability for a fixed pair of development batches."""


def _scores(batch):
    """Return 100 times the mean and the MAD with common denominator 16**2."""
    if (type(batch) not in (list, tuple) or len(batch) != 16
            or any(type(x) is not int for x in batch)):
        raise ValueError("A development batch must contain 16 integers")
    total = sum(batch)
    return 1600*total, sum(abs(16*x-total) for x in batch)


def distances(gate, a, b):
    """Minimum integer L-infinity distance to each action, or None if impossible.

    Admission depends only on u. Every admissible u can be combined with every
    (w, v) pair. Thus enumerating both factors separately is equivalent to
    enumerating the entire product for a maximum-coordinate distance. Rejection
    can always leave w and v at their original values.
    """
    if (type(gate) not in (list, tuple) or len(gate) != 3
            or any(type(x) is not int or not -100 <= x <= 100 for x in gate)
            or gate[1] < 0):
        raise ValueError("Invalid gate")
    u0, w0, v0 = gate
    first, spread_a = _scores(a)
    second, spread_b = _scores(b)
    result = {"R": None, "A": None, "W": None}
    admit = None
    for u in range(-100, 101):
        step = abs(u-u0)
        if first > u*spread_a:
            if admit is None or step < admit:
                admit = step
        elif result["R"] is None or step < result["R"]:
            result["R"] = step
    if admit is None:
        return result
    for w in range(101):
        mean_score = w*first + (100-w)*second
        spread = w*spread_a + (100-w)*spread_b
        base = max(admit, abs(w-w0))
        for v in range(-100, 101):
            action = "A" if mean_score > v*spread else "W"
            radius = max(base, abs(v-v0))
            if result[action] is None or radius < result[action]:
                result[action] = radius
    return result
