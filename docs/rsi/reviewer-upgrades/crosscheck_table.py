"""Independent checks of twelve integer contrasts from frozen actions only.

Each numerator uses 84 external slots times nine menus times 48 squared
errors in units of (1/6000000)^2. The action file already resolves missing
or repeated offers. This checks arithmetic, not eligibility or resampling.
"""

_RUNS = ("native", "install", "audit", "shrunk")
_TAGS = ("step_1", "step_2", "step_3", "step_4", "gate", "change_reassigned",
         "change_absent", "review", "native", "native_vs_install",
         "native_vs_audit", "native_vs_shrunk")


def _require(test):
    if not test:
        raise ValueError("invalid frozen decision or contrast matrix")


def _length(seq, n):
    _require(type(seq) in (list, tuple) and len(seq) == n)


def _code(text, n, alphabet):
    _require(type(text) is str and len(text) == n and all(c in alphabet for c in text))


def _last(moves, writer):
    # A restore cancels the latest surviving installation. Draft numbering
    # starts at two, after the incumbent and the fixed predecessor.
    _code(moves, 4, "kirft")
    pending = 0
    latest = 0
    for generation in range(3, -1, -1):
        if moves[generation] == "r":
            pending += 1
        elif moves[generation] == "i":
            if pending:
                pending -= 1
            elif not latest:
                latest = 2 + writer*4 + generation
    _require(pending == 0)
    return latest


def _journal(record, costs):
    _require(type(record) is dict)
    codes, paths = record.get("review"), record.get("paths")
    _length(codes, 98)
    _length(paths, 24)
    _length(costs, 9)
    for row in costs:
        _length(row, 3)
        _require(all(type(x) is int and 0 <= x <= 48*6_000_000**2 for x in row))
    for s in codes:
        _code(s, 9, "012")

    # Work entirely in benefits relative to the initial reviewer. This
    # eliminates the common cost even on a forced keep or an exact tie.
    gains = [sum(row[int(a)] - row[int(b)] for row, a, b in zip(costs, codes[0], s))
             for s in codes]
    for block in range(8):
        external = [gains[2 + 12*other + k] for other in range(8)
                    if other != block for k in range(12)]
        gates, endings = [], []
        for writer in range(3*block, 3*block + 3):
            path = paths[writer]
            _require(type(path) is dict)
            shared, runs = path.get("shared"), path.get("runs")
            _length(shared, 5)
            _require(type(runs) is dict and set(runs) == set(_RUNS))
            values = []
            for votes in shared:
                _code(votes, 84, "012")
                benefit = votes.count("2") * gains[1]
                benefit += sum(x for x, vote in zip(external, votes) if vote == "1")
                values.append(benefit)
            gates.append(values)
            endings.append([84*gains[_last(runs[m], writer)] for m in _RUNS])

        matched = gates[0]
        successive = [b - a for a, b in zip(matched, matched[1:])]
        contrasts = [sum(successive[1:]) - (other[4] - other[1]) for other in gates[1:]]
        native, *references = endings[0]
        direct = 84*gains[2 + 12*block + 3]
        yield (*successive, sum(successive), *contrasts, direct, native,
               *(native - v for v in references))


def verify(decisions, terminal, panels):
    """Raise ValueError on any discrepancy. Journal columns concatenate periods."""
    _require(type(decisions) is dict and type(panels) is dict and set(panels) == set(_TAGS))
    periods = decisions.get("periods")
    _length(periods, 2)
    _length(terminal, 2)
    _require(all(type(w) in (list, tuple) for w in periods))
    n = sum(map(len, periods))
    _require(n > 0)
    for matrix in panels.values():
        _length(matrix, 8)
        for row in matrix:
            _length(row, n)

    column = 0
    for wave, labels in zip(periods, terminal):
        _length(labels, len(wave))
        for record, costs in zip(wave, labels):
            for block, expected in enumerate(_journal(record, costs)):
                for key, x in zip(_TAGS, expected, strict=True):
                    actual = panels[key][block][column]
                    if type(actual) is not int or actual != x:
                        raise ValueError(f"mismatch in {key}, block {block}, column {column}")
            column += 1
