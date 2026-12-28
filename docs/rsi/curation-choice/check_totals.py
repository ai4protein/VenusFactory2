"""Check audit losses, reading utility and raw counts from frozen action strings."""

from collections import Counter


_ACTIONS = ("hold", "adopt", "revert")
_ERRORS = ("harm_adopt", "harm_revert", "miss_adopt", "miss_revert")
_COSTS = ("loss", "regret") + _ERRORS
_EVENTS = _ACTIONS + ("suboptimal",) + _ERRORS
_MEANS = _COSTS + ("read", "suboptimal") + _ACTIONS


def _require(ok, where):
    if not ok:
        raise ValueError(f"Profile mismatch at {where}")


def _options(episode):
    _require(len(episode) == 12, "episode length")
    for row in episode:
        _require(len(row) == 4 and all(type(p) is int and 0 <= p <= 1000 for p in row)
                 and row[3] <= 1, "article")
    audit = episode[4:]
    losses, hits = [], []
    for version in range(3):
        square_sum = sum((row[version] - 1000 * row[3])**2 for row in audit)
        losses.append((square_sum + 4) // 8)
        order = sorted(range(8), key=lambda i: (-audit[i][version], i))
        hits.append(sum(audit[i][3] for i in order[:2]))

    options = []
    for index, cost in enumerate(losses):
        regret = cost - min(losses)
        metrics = dict(loss=cost, read=hits[index], regret=regret,
                       suboptimal=int(regret > 0))
        for i, action in enumerate(_ACTIONS):
            metrics[action] = int(index == i)
            if i:
                metrics["harm_" + action] = max(0, cost - losses[0]) if i == index else 0
                metrics["miss_" + action] = max(0, cost - losses[i]) if i != index else 0
        options.append((metrics, tuple(k for k in _EVENTS if metrics[k])))
    return options


def check(groups, actions, profiles):
    """Verify all reported methods. Extra fields within each profile are allowed."""
    try:
        _require(groups and actions and set(actions) == set(profiles), "methods or groups")
        cases = []
        for group in groups:
            size = len(group)
            _require(1 <= size <= 3, "group size")
            # A group of one, two or three episodes always has six units
            # per writer. This keeps the two kinds of totals independent.
            cases.extend((6 // size, _options(episode)) for episode in group)
        mass = 18 * len(groups)
        for name, strings in actions.items():
            _require(isinstance(strings, (list, tuple)) and len(strings) == 3
                     and all(type(s) is str and len(s) == len(cases)
                             and not set(s).difference("012") for s in strings),
                     (name, "actions"))
            weighted, raw = Counter(), Counter()
            for i, (weight, choices) in enumerate(cases):
                for line in strings:
                    metrics, events = choices[int(line[i])]
                    raw.update(events)
                    raw["decisions"] += 1
                    for key, value in metrics.items():
                        weighted[key] += weight * value
            profile = profiles[name]
            for key in _MEANS:
                denominator = mass * (1000 if key in _COSTS else 1)
                wanted = round(weighted[key] / denominator, 9)
                _require(type(profile[key]) in (int, float) and profile[key] == wanted,
                         (name, key))
            for key in ("decisions",) + _EVENTS:
                value = profile["raw"][key]
                _require(type(value) is int and value == raw[key], (name, "raw", key))
    except (KeyError, IndexError, TypeError, AttributeError) as exc:
        raise ValueError("Malformed totals input") from exc
    return True
