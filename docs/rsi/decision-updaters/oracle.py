"""Independent integer oracle for a four-window forecasting episode."""

_UNIT = 1_000_000
_DEN = 6 * _UNIT
_SQUARED = 4 * _DEN**2
_SCREEN = range(4, 8)
_CHECK = range(8, 12)
_TARGET = range(12, 16)


def _integer(value, bound):
    return type(value) is int and 0 <= value <= bound


def _vector(values, bound):
    if (type(values) not in (tuple, list) or len(values) != 16 or
            not all(_integer(v, bound) for v in values)):
        raise ValueError("Expected 16 bounded integers")


def expected(probabilities, labels, prevalence, initial):
    """Return the installed state, switch features and terminal losses.

    A common denominator of six million represents all forecasts exactly.
    All comparisons and differences use integers, including near ties.
    Only the returned features and mean losses use floating point.
    """
    _vector(probabilities, _UNIT)
    _vector(labels, 1)
    if not _integer(prevalence, _UNIT):
        raise ValueError("Invalid prevalence")
    if type(initial) is not str or initial not in ("word", "local"):
        raise ValueError("Invalid initial program")

    positives = sum(labels[:4]) * _UNIT
    offset = positives - sum(probabilities[:4])
    word = tuple(6 * p for p in probabilities)
    local = (positives + 2 * prevalence,) * 16
    proposal = tuple(min(_DEN, max(0, p + offset)) for p in word)
    programs = {"word": word, "local": local}

    def errors(series, indices):
        return sum((series[i] - _DEN * labels[i])**2 for i in indices)

    rival = "local" if initial == "word" else "word"
    switched = errors(programs[rival], _SCREEN) < errors(programs[initial], _SCREEN)
    current = rival if switched else initial
    displaced = initial if switched else None
    base = programs[current]
    alternatives = {"install": proposal}
    if switched:
        alternatives["restore"] = programs[initial]

    options = {}
    for action, other in alternatives.items():
        shifts = [other[i] - base[i] for i in _TARGET]
        options[action] = [
            (errors(base, _SCREEN) - errors(other, _SCREEN)) / _SQUARED,
            (errors(base, _CHECK) - errors(other, _CHECK)) / _SQUARED,
            sum(delta**2 for delta in shifts) / _SQUARED,
            sum(shifts) / (4 * _DEN),
            float(current == "word"),
            float(switched),
            float(action == "restore"),
        ]

    loss = {"keep": errors(base, _TARGET) / _SQUARED}
    for action, other in alternatives.items():
        loss[action] = errors(other, _TARGET) / _SQUARED
    return dict(current=current, displaced=displaced, options=options, loss=loss)
