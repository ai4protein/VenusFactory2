"""Independent numerical review of the three fixed program offers.

Each input contains twelve development groups in release order. Columns
are the starting program and the three offers. All losses are integer totals
for six targets, in units of 1/2400. No held-out data enter this calculation.
"""


def _validate(rows):
    if type(rows) not in (tuple, list) or len(rows) != 12:
        raise ValueError("Expected twelve development groups")
    for row in rows:
        if (type(row) not in (tuple, list) or len(row) != 4
                or any(type(loss) is not int or not 0 <= loss <= 14400 for loss in row)):
            raise ValueError("Expected four integer losses in [0, 14400] per group")


def audit(real, shifted, mode):
    """Return the stack after each decision and the evidence before the decision.

    Margin is the smallest remaining advantage of the original winner over
    the incumbent after deleting one group. Point reports it without a veto.
    """
    if type(mode) is not str or mode not in ("cumulative", "recent", "point", "shifted"):
        raise ValueError("Unknown review mode")
    _validate(real)
    _validate(shifted)
    source = shifted if mode == "shifted" else real
    stack = [0]
    report = []
    for offer in (1, 2, 3):
        end = 4 * offer
        rows = source[end-4:end] if mode == "recent" else source[:end]
        current = stack[-1]
        options = [current]
        if len(stack) > 1:
            options.append(stack[-2])
        options.append(offer)
        totals = [sum(row[k] for row in rows) for k in options]
        winner = options[totals.index(min(totals))]

        # Keep the selected pair fixed and recompute both totals from scratch.
        margins = []
        for drop in range(len(rows)):
            kept = rows[:drop] + rows[drop+1:]
            margins.append(sum(row[current] for row in kept) - sum(row[winner] for row in kept))
        margin = min(margins)
        if winner == current or (mode != "point" and margin <= 0):
            action = "reject"
        elif winner == offer:
            stack.append(offer)
            action = "accept"
        else:
            stack.pop()
            action = "rollback"
        report.append(dict(action=action, stack=stack.copy(), options=options,
                           totals=totals, winner=winner, margin=margin))
    return report
