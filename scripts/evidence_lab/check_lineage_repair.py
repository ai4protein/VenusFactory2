"""Independent, exact gate repair for a small history of development cases."""


def _moments(batch):
    if (type(batch) is not list or len(batch) != 16
            or any(type(x) is not int for x in batch)):
        raise ValueError("Expected sixteen integer outcomes")
    total = sum(batch)
    # Both features scaled by 16 squared. The scale cancels in comparisons.
    return 16*total, sum(abs(16*x-total) for x in batch)


def _vote(features, cutoff):
    return tuple(100*mean > cutoff*spread for mean, spread in features)


def _cells(features, current):
    """Represent every constant-vote interval by the nearest legal threshold.

    The first integer to fail the strict test is ceil(100*mean/spread).
    With zero spread the vote never depends on the threshold. For fixed
    votes, reducing absolute displacement improves one or both distance
    criteria, irrespective of the other two coordinates.
    """
    edges = {-100, 101}
    for mean, spread in features:
        if spread:
            first_failure = -((-100*mean)//spread)
            if -100 < first_failure <= 100:
                edges.add(first_failure)
    ordered = sorted(edges)
    for left, right in zip(ordered, ordered[1:]):
        nearest = min(max(current, left), right-1)
        yield nearest, _vote(features, nearest)


def _review(early, middle, weight):
    return [(weight*a+(100-weight)*b, weight*da+(100-weight)*db)
            for (a, da), (b, db) in zip(early, middle, strict=True)]


def _returns(rewards, admitted, retained):
    return tuple((trial+final if keep else trial) if enter else 0
                 for (trial, final), enter, keep in zip(rewards, admitted, retained, strict=True))


def propose(gate, cases):
    """Find the closest highest-value gate with no case worse than its incumbent."""
    if (type(gate) is not list or len(gate) != 3 or any(type(x) is not int or abs(x) > 100 for x in gate)
            or gate[1] < 0):
        raise ValueError("Invalid incumbent gate")
    if type(cases) is not list or len(cases) > 3:
        raise ValueError("Expected up to three historical cases")
    early, middle, rewards = [], [], []
    for case in cases:
        if type(case) is not tuple or len(case) != 3:
            raise ValueError("Expected a tuple of three batches")
        a, b, c = case
        early.append(_moments(a))
        middle.append(_moments(b))
        _moments(c)
        rewards.append((sum(b), sum(c)))
    if len(cases) < 2:
        return gate.copy()

    u0, w0, v0 = gate
    baseline = _returns(rewards, _vote(early, u0), _vote(_review(early, middle, w0), v0))
    best = (-sum(baseline), 0, 0, u0, w0, v0)
    admissions = list(_cells(early, u0))
    for w in range(101):
        for v, keep in _cells(_review(early, middle, w), v0):
            for u, enter in admissions:
                values = _returns(rewards, enter, keep)
                if any(y < x for x, y in zip(baseline, values, strict=True)):
                    continue
                distances = abs(u-u0), abs(w-w0), abs(v-v0)
                candidate = (-sum(values), max(distances), sum(distances), u, w, v)
                if candidate < best:
                    best = candidate
    return list(best[-3:])
