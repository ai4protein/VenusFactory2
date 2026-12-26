"""Independent scoring audit for the randomized operator forks, without file I/O."""
from hashlib import sha256

from scripts.evidence_lab import check_feedback_operator as replay


RANDOMIZED = ("paired", "mixed", "pooled")
ARMS = (*RANDOMIZED, "parent", "empirical")
PACKETS = tuple(map(str, range(1, 61)))
SLOTS = {f"p{i:02}-{arm}" for i in range(1, 61) for arm in RANDOMIZED}
EMPIRICAL = {key: [1, 100, 1000, 20, 0, 0] for key in replay.BRANCHES}


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _schedule(data):
    _require(type(data) is dict and set(data) == {"results", "parents", "usage"},
             "Unexpected fork record")
    results, parents, usage = data["results"], data["parents"], data["usage"]
    _require(all(type(d) is dict for d in (results, parents, usage))
             and set(results) == set(usage) == SLOTS and set(parents) == set(replay.PATHS),
             "Incomplete packet allocation")
    for spec in parents.values():
        if spec != replay.EMPTY:
            replay._program(spec)
    programs = {}
    deliveries = dict.fromkeys(RANDOMIZED, 0)
    complete = 0
    for p in PACKETS:
        i = int(p)
        parent = str((i-1) % 12+1)
        rules = programs[p] = {"parent": parents[parent], "empirical": EMPIRICAL}
        valid = 0
        for arm in RANDOMIZED:
            slot = f"p{i:02}-{arm}"
            event = results[slot]
            _require(type(event) is dict and set(event) == {"packet", "arm", "parent", "proposal", "error"}
                     and type(event["packet"]) is int and event["packet"] == i
                     and event["arm"] == arm and event["parent"] == parent, "Wrong packet identity")
            spec, error = event["proposal"], event["error"]
            _require(type(usage[slot]) is dict and "error" in usage[slot] and usage[slot]["error"] == error,
                     "Usage and proposal disagree")
            if error is None:
                replay._program(spec)
                deliveries[arm] += 1
                valid += 1
                rules[arm] = spec
            else:
                _require(type(error) is str and error.strip() and spec is None, "Invalid failed proposal")
                rules[arm] = parents[parent]
        complete += valid == len(RANDOMIZED)
    return programs, deliveries, complete


def _sign_blocks(values):
    """All signed sums for each consecutive 12-bit part of a 60-bit swap mask."""
    _require(len(values) == 60 and all(type(v) is int for v in values), "Expected 60 raw contrasts")
    blocks = []
    for start in range(0, 60, 12):
        terms = values[start:start+12]
        sums = [sum(terms)]
        for value in terms:
            sums += [s-2*value for s in sums]
        blocks.append(sums)
    return blocks


def _randomization(differences):
    """Count two-sided exceedances, including equality, before adding one."""
    tests = {arm: (_sign_blocks(row), abs(sum(row))) for arm, row in differences.items()}
    counts = dict.fromkeys(tests, 0)
    for r in range(1, 65536):
        digest = sha256(f"vf-fork-test-v1|{r}".encode("ascii")).digest()
        mask = int.from_bytes(digest[-8:], "big")
        indexes = [(mask >> shift) & 4095 for shift in (0, 12, 24, 36, 48)]
        for arm, (blocks, observed) in tests.items():
            signed = sum(block[i] for block, i in zip(blocks, indexes))
            counts[arm] += abs(signed) >= observed
    return {arm: dict(count=c, draws=65535, p=(c+1)/65536) for arm, c in counts.items()}


def verify(data, adaptation, groups, losses):
    """Fit all deliveries on aligned examples. Check all raw group costs before testing.

    Report means and savings in percentage points per period. Randomization uses
    the 60 packet totals, never individual groups or the 12 parent averages.
    """
    programs, deliveries, complete = _schedule(data)
    replay._validate(adaptation, 4000)
    _require(type(groups) in (tuple, list) and len(groups) >= 200, "Incomplete external assessment")
    n = len(groups)
    _require(type(losses) is dict and set(losses) == set(ARMS)
             and all(type(v) is dict and set(v) == set(PACKETS) for v in losses.values()),
             "Incomplete loss archive")
    context = replay._context(adaptation)
    fixed, targets, _ = replay._project(groups)
    cache = {}

    def benefits(branch, spec):
        key = branch, None if spec is None else tuple(spec)
        if key not in cache:
            amounts = [0]*n
            if spec is not None:
                decision = replay._table(spec, context[branch])
                for features, changes in targets[branch].items():
                    if replay._switch(spec, decision, features):
                        for group, gain in changes.items():
                            amounts[group] += gain
            cache[key] = amounts
        return cache[key]

    sums = {arm: [] for arm in ARMS}
    verified = 0
    for p in PACKETS:
        for arm in ARMS:
            observed = losses[arm][p]
            _require(type(observed) is list and len(observed) == n, "Incomplete group vector")
            effects = [benefits(k, programs[p][arm][k]) for k in replay.BRANCHES]
            amount = 0
            for j, value in enumerate(observed):
                expected = fixed["empty"][j]-sum(effect[j] for effect in effects)
                _require(type(value) is int and value == expected,
                         f"Raw loss mismatch for packet {p}, arm {arm}, group {j+1}")
                amount += expected
                verified += 1
            sums[arm].append(amount)

    contrasts = {arm: [a-b for a, b in zip(row, sums["paired"], strict=True)]
                 for arm, row in sums.items() if arm != "paired"}
    scale = n*60*80*200
    tests = _randomization({k: contrasts[k] for k in ("mixed", "pooled")})
    return dict(groups=n, verified_losses=verified, deliveries=deliveries, complete_triples=complete,
                means={k: sum(v)/scale for k, v in sums.items()},
                savings={k: sum(v)/scale for k, v in contrasts.items()}, randomization=tests)
