"""Scalar audit of one complete lower path, independent of the execution engine.

Hit counts and fifth-place ties are observations. This checker tests feasibility
and their consequences, not the identities or rankings behind those counts.
"""
from fractions import Fraction


UNIT = 30240
FULL = 100*UNIT
PROGRAM = set("base pairs update review cuts penalty".split())
RECORD = set("weights own base cutoff_ties solo prefix cuts votes action costs realized".split())
NAMES = set("w mean last spread balance miss harm back late n".split())
ARITY = dict(abs=1, neg=1, add=2, sub=2, min=2, max=2, mul=2, pos=3)


def require(condition, field):
    if not condition:
        raise ValueError(field)


def integer(value, low, high):
    return type(value) is int and low <= value <= high


def vector(items, size, low, high):
    require(type(items) is list and len(items) == size
            and all(integer(x, low, high) for x in items), "integer vector")


def instructions(tree):
    """Validate the program and flatten its update in operand-first order."""
    require(type(tree) is dict and set(tree) == PROGRAM, "program")
    vector(tree["base"], 12, -100, 100)
    vector(tree["cuts"], 3, -20, 20)
    vector(tree["penalty"], 3, 0, 100)
    require(type(tree["review"]) is list and len(tree["review"]) == 3, "review")
    for n, row in enumerate(tree["review"], 1):
        vector(row, n, -10, 10)
        require(any(row), "zero review")
    require(type(tree["pairs"]) is list and len(tree["pairs"]) <= 12, "products")
    for pair in tree["pairs"]:
        vector(pair, 3, -100, 100)
        require(all(0 <= i < 12 for i in pair[:2]), "column index")
    code = []

    def visit(node, depth):
        require(depth <= 8, "expression depth")
        if type(node) is list:
            require(node and type(node[0]) is str and ARITY.get(node[0]) == len(node)-1,
                    "operation")
            for operand in node[1:]:
                visit(operand, depth+1)
            code.append(node[0])
        else:
            require(integer(node, -100, 100) or type(node) is str and node in NAMES, "operand")
            code.append(node)
        require(len(code) <= 63, "expression size")

    visit(tree["update"], 1)
    return code


def clamp(n):
    return max(-100, min(n, 100))


def delta(code, values):
    stack = []
    for token in code:
        if type(token) is int:
            stack.append(token)
        elif token in NAMES:
            stack.append(values[token])
        elif token in ("abs", "neg"):
            stack[-1] = abs(stack[-1]) if token == "abs" else -stack[-1]
        elif token == "pos":
            no, yes, test = stack.pop(), stack.pop(), stack.pop()
            stack.append(yes if test > 0 else no)
        else:
            b, a = stack.pop(), stack.pop()
            if token == "mul":
                stack.append(int(Fraction(a*b, 100)))
            elif token == "add":
                stack.append(clamp(a+b))
            elif token == "sub":
                stack.append(clamp(a-b))
            else:
                stack.append(min(a, b) if token == "min" else max(a, b))
    return stack[0]


def updated(base, code, columns, costs):
    n = len(columns)
    if n == 0:
        return base

    def rate(total, periods):
        return clamp(int(Fraction(10*total, periods*UNIT)))

    signals = {"n": n}
    for name, indices in (("miss", (0, 2)), ("harm", (1, 3)), ("back", (4,)), ("late", (5,))):
        signals[name] = rate(sum(row[j] for row in costs for j in indices), 4*n)
    result = []
    for w, data in zip(base, zip(*columns), strict=True):
        signs = sum(1 if v > 0 else -1 if v < 0 else 0 for v in data)
        signals.update(w=w, mean=rate(sum(data), 4*n), balance=int(Fraction(100*signs, n)),
                       last=rate(data[-1], 4), spread=rate(max(data)-min(data), 4))
        result.append(clamp(w+delta(code, signals)))
    return result


def refit(history, prior, scales, penalties):
    """Enumerate breakpoints, replaying each suffix without a running score sum."""
    def reward(cuts, start):
        value = 0
        for scores, gains in history:
            for j in range(start, 3):
                if scores[j] <= cuts[j]:
                    break
                value += gains[j]
        return value

    fitted = prior.copy()
    for j in (2, 1, 0):
        points = {prior[j]}
        for scores, _ in history:
            points.update((scores[j], scores[j]-1))
        options = []
        for point in points:
            fitted[j] = point
            distance = abs(point-prior[j])
            net = scales[j]*reward(fitted, j) - penalties[j]*distance
            options.append((-net, distance, point))
        fitted[j] = min(options)[2]
    return fitted if reward(fitted, 0) > reward(prior, 0) else prior


def audit_row(row, width, tick):
    require(type(row) is dict and set(row) == RECORD, "path fields")
    vector(row["weights"], 12, -100, 100)
    vector(row["own"], 4, 0, 5*width)
    vector(row["base"], 4, 0, 5*width)
    vector(row["cutoff_ties"], 4, 0, width)
    vector(row["solo"], 12, -4*FULL, 4*FULL)
    vector(row["prefix"], 4, -FULL, FULL)
    vector(row["cuts"], 3, -30*FULL-1, 30*FULL)
    vector(row["costs"], 6, 0, 3*FULL)
    require(integer(row["action"], 0, 3) and integer(row["realized"], -3*FULL, 3*FULL),
            "action or payoff")
    require(type(row["votes"]) is list and len(row["votes"]) == 3
            and all(type(v) is bool for v in row["votes"]), "votes")
    baseline = sum(row["base"])
    for value in row["solo"]:
        hits, remainder = divmod(value, tick)
        require(remainder == 0 and 0 <= baseline+hits <= 20*width, "singleton hits")


def verify(tree, path, width):
    """Raise ValueError on the first mismatch. No I/O or update to supplied records."""
    require(integer(width, 1, 10), "block width")
    require(type(path) is list and len(path) in (4, 8, 12, 16, 20), "complete panel")
    code = instructions(tree)
    tick = FULL//(5*width)
    scale = [sum(map(abs, coeff)) for coeff in tree["review"]]
    prior = [c*s*UNIT for c, s in zip(tree["cuts"], scale, strict=True)]
    histories, columns, costs = [], [], []
    for row in path:
        audit_row(row, width, tick)
        require(row["weights"] == updated(tree["base"], code, columns, costs), "weight history")
        cuts = refit(histories, prior, scale, tree["penalty"])
        require(row["cuts"] == cuts, "fitted thresholds")
        stage = [(a-b)*tick for a, b in zip(row["own"], row["base"], strict=True)]
        require(row["prefix"] == stage, "stage gains")
        scores = [sum(w*stage[k] for k, w in enumerate(coeff)) for coeff in tree["review"]]
        votes = [s > cut for s, cut in zip(scores, cuts, strict=True)]
        action = next((j for j in range(3) if not votes[j]), 3)
        require(row["votes"] == votes and row["action"] == action, "decision")

        # Enumerate what is attainable by stopping after each paid period.
        stops = [sum(stage[1:j+1]) for j in range(4)]
        losses = [0]*6
        for j in range(min(action+1, 3)):
            stop, advance = stops[j], max(stops[j+1:])
            if action == j:
                losses[2*j] = max(0, advance-stop)
            else:
                losses[2*j+1] = max(0, stop-advance)
        require(row["costs"] == losses and row["realized"] == stops[action]
                and sum(losses) == max(stops)-stops[action], "decision accounting")
        histories.append((scores, stage[1:]))
        columns.append(row["solo"])
        costs.append(losses)
