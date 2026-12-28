"""Independent support counts from anonymous episode forecasts only."""

from oracle import expected


_ACTIONS = ("keep", "install", "restore")
_SCALE = 6_000_000
_DEN = 4 * _SCALE**2
_MINIMUM = _DEN // 500  # Exactly 0.002 Brier.


def _check(ok):
    if not ok:
        raise ValueError("Invalid anonymous screen panel")


def _seq(obj, n):
    _check(type(obj) in (tuple, list) and len(obj) == n)


def _losses(episode):
    # Every four-article loss lies on the 1/_DEN lattice. Since _DEN
    # is below 2**48, binary64 conversion cannot change the nearest tick.
    return {k: round(x * _DEN) for k, x in episode["loss"].items()}


def _parents(episode):
    # Scores are the unmodified parents' raw floats. Strict comparison
    # preserves priority keep, install, restore even at exact ties.
    scores = {"keep": (0., 0., 0.)}
    for action in _ACTIONS[1:]:
        if action in episode["options"]:
            b, c, d = episode["options"][action][:3]
            scores[action] = (b / 2 + c / 2, c, (b + 3*c - d) / 4)
    return {max(scores, key=lambda k: scores[k][i]) for i in range(3)}


def _fixed(p, y, prior):
    # Nine times the loss denominator also represents the arithmetic
    # mean forecast before squaring. All four methods are unrestricted.
    count = sum(y[:4]) * 1_000_000
    local = count + 2 * prior
    offset = count - sum(p[:4])
    totals = [0] * 4
    for word, label in zip(p[12:], y[12:], strict=True):
        word *= 6
        proposal = min(_SCALE, max(0, word + offset))
        forecasts = (3 * word, 3 * local, 3 * proposal, word + local + proposal)
        for i, forecast in enumerate(forecasts):
            totals[i] += (forecast - 3 * _SCALE * label)**2
    return totals


def _journal(ep, donor, prior):
    p, y = ep
    _seq(y, 16)
    _seq(donor[1], 16)
    shuffled = tuple(y[:12]) + tuple(donor[1][12:])
    wins, harms, exercised = set(), set(), set()
    best_changed = regret_changed = False
    oracle_sum = 0
    for initial in ("word", "local"):
        actual = expected(p, y, prior, initial)
        other = expected(p, shuffled, prior, initial)
        _check(actual["options"] == other["options"])
        a, b = _losses(actual), _losses(other)
        best = min(a.values())
        oracle_sum += best
        first = {k for k in a if a[k] == best}
        second = {k for k in b if b[k] == min(b.values())}
        taken = _parents(actual)
        best_changed |= first != second
        regret_changed |= bool(taken & (first ^ second))
        for k, loss in a.items():
            if min(x for j, x in a.items() if j != k) - loss >= _MINIMUM:
                wins.add(k)
            baseline = best if k == "keep" else a["keep"]
            if loss - baseline >= _MINIMUM:
                harms.add(k)
                if k in taken:
                    exercised.add(k)
    return (wins, harms, exercised), best_changed, regret_changed, oracle_sum, _fixed(p, y, prior)


def _endpoint(waves, index, prior):
    counts = {k: [0, 0, 0] for k in ("win", "harm", "exercised")}
    fixed = [0] * 4
    n = best = regret = oracle = 0
    for wave in waves:
        cut = len(wave) // 2
        for half in (wave[:cut], wave[cut:]):
            for i, journal in enumerate(half):
                donor = half[(i + 1) % len(half)]
                sets, changed, toggled, total, references = _journal(
                    journal[index], donor[index], prior)
                n += 1
                best += changed
                regret += toggled
                oracle += total
                for values, actions in zip(counts.values(), sets, strict=True):
                    for j, k in enumerate(_ACTIONS):
                        values[j] += int(k in actions)
                for j, value in enumerate(references):
                    fixed[j] += value
    _check(n > 0)
    # Pick one constant method globally, then subtract the oracle averaged
    # over both starts in each journal. A negative room is possible.
    room = (2 * min(fixed) - 9 * oracle) / (18 * n * _DEN)
    return dict(**counts, best_changed=best, regret_changed=regret, room=room)


def verify(panel):
    """Return one support dictionary per endpoint, without gate decisions."""
    _check(type(panel) is dict and "prior" in panel and "waves" in panel)
    prior, waves = panel["prior"], panel["waves"]
    _seq(prior, 2)
    _seq(waves, 4)
    for wave in waves:
        _check(type(wave) in (list, tuple))
        for journal in wave:
            _seq(journal, 2)
            for ep in journal:
                _seq(ep, 2)
    return [_endpoint(waves, i, prior[i]) for i in range(2)]
