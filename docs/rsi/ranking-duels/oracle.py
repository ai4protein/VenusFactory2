"""Reference decision on a rank-only pool, using closed probes and exact votes."""

from fractions import Fraction


_PRIOR = (2, 6, 2, 3, 1, 6)
_ARMS = ("full", "cold", "generate", "approve", "unconditional", "constant",
         "no_return", "never", "always")


def _vector(x):
    return type(x) is tuple and len(x) == 6 and all(type(v) is int for v in x)


def _check(rows, stack, cue, history, arm, allow):
    if (type(rows) is not tuple or len(rows) != 8 or not all(map(_vector, rows))
            or any(sorted(column) != list(range(8)) for column in zip(*rows))):
        raise ValueError("Expected eight rows of six ranks, without labels")
    if (type(stack) is not tuple or not stack
            or any(not _vector(v) or min(v) < 0 or sum(v) != 120 for v in stack)):
        raise ValueError("Expected a nonempty stack of versions")
    if not _vector(cue) or arm not in _ARMS or type(allow) is not bool:
        raise ValueError("Invalid cue or decision mode")
    if type(history) is not tuple:
        raise ValueError("Expected a tuple of closed probes")
    for event in history:
        if type(event) is not tuple or len(event) != 7:
            raise ValueError("Invalid probe shape")
        move, sign, count, prior, delta, result, mistake = event
        if (move not in ("A", "R") or type(sign) is not int or abs(sign) > 1
                or type(count) is not int or not 0 <= count <= 6
                or not _vector(prior) or not _vector(delta)
                or type(result) is not int or abs(result) > 1 or type(mistake) is not bool):
            raise ValueError("Invalid probe fields")


def _dot(left, right):
    return sum(a * b for a, b in zip(left, right, strict=True))


def _draft(cue, history, arm):
    if arm == "constant":
        cue = (0,) * 6
    # Accumulate the two prior copies and one or two copies of each
    # observation before applying the positive floor.
    start = tuple(a + x for a, x in zip(_PRIOR, cue, strict=True))
    scores = [2 * s for s in start]
    if arm not in ("cold", "approve", "constant"):
        for _, _, _, prior, delta, result, _ in history:
            copies = 2 if arm != "unconditional" and _dot(cue, prior) > 0 else 1
            for j in range(6):
                scores[j] += copies * (start[j] + 3 * delta[j] * result)
    mass = [max(1, s) for s in scores]
    quotas = [Fraction(120 * s, sum(mass)) for s in mass]
    seats = [int(q) for q in quotas]
    order = sorted(range(6), key=lambda j: (seats[j] - quotas[j], j))
    for j in order[:120 - sum(seats)]:
        seats[j] += 1
    return tuple(seats)


def _vote(move, held, challenger, evidence):
    d = _dot(challenger, _PRIOR) - _dot(held, _PRIOR)
    sign = (d > 0) - (d < 0)
    count = sum(a > b for a, b in zip(challenger, held, strict=True))
    numerator, denominator = 0, 3
    for past, old_sign, old_count, _, _, result, _ in evidence:
        if past == move:
            weight = 1 + (sign == old_sign) + (count == old_count)
            numerator += weight * result
            denominator += weight
    return d + Fraction(40 * numerator, denominator)


def step(rows, stack, cue, history, arm, allow):
    """Return a single pre-label decision. The caller supplies history in
    move-minus-hold orientation and controls whether this pool permits a probe.
    """
    _check(rows, stack, cue, history, arm, allow)
    draft = _draft(cue, history, arm)
    anchor = next(i for i, row in enumerate(rows) if row[5] == 7)
    candidates = [i for i in range(8) if i != anchor]

    def runner(weights):
        return max(candidates, key=lambda i: _dot(rows[i], weights))

    # Offer predecessor before draft to retain R when both runners coincide.
    runners = {"H": runner(stack[-1])}
    if arm != "no_return" and len(stack) > 1:
        previous = runner(stack[-2])
        if previous != runners["H"]:
            runners["R"] = previous
    offered = runner(draft)
    if offered not in runners.values():
        runners["A"] = offered

    evidence = () if arm in ("cold", "generate", "constant") else history
    vote = {"H": Fraction(0)}
    for move in ("R", "A"):
        if move in runners:
            vote[move] = _vote(move, rows[runners["H"]], rows[runners[move]], evidence)
    # Insertion order resolves all ties, including a refusal with two rivals.
    choice = max(vote, key=vote.get)
    compare = max((m for m in vote if m != "H"), key=vote.get, default=None)
    probe = (allow and compare is not None and arm != "never"
             and (arm == "always" or abs(vote[compare]) <= 12))
    if probe:
        rival = compare if choice == "H" else "H"
        read = (runners[choice], runners[rival])
    else:
        read = (anchor, runners[choice])

    after = stack
    if choice == "R":
        after = stack[:-1]
    elif choice == "A":
        after = stack + (draft,)
    return dict(draft=draft, choice=choice, compare=compare, probe=probe,
                read=read, runners=runners, vote=vote, after=after)
