"""Descriptive local regret. A decision is never used as an independent replicate."""

from collections import Counter, defaultdict

from eval_scores import DEN, SLOT_DEN, SLOTS, items, menu_outcome
from transport import need
from trial import ACTION

THRESHOLDS = ("any", "material")


def indicators(y, selection, threshold):
    """Both types of missed opportunity can occur on the same keep."""
    need(selection in y and 0 in y and set(y) <= {0, 1, 2})
    best = max(y.values())
    keep = y[0]
    picked = y[selection]
    regret = best - picked
    name = ACTION[selection]
    result = Counter()
    install = y.get(1, keep) - keep >= threshold
    restore = y.get(2, keep) - keep >= threshold
    if install:
        result["better_install"] += 1
    if restore:
        result["better_return"] += 1
    if install and restore:
        result["better_both"] += 1
    if selection == 0:
        if install:
            result["missed_install"] += 1
        if restore:
            result["missed_return"] += 1
        if install and restore:
            result["missed_both"] += 1
    if regret >= threshold:
        result["errors"] += 1
        result["error_" + name] += 1
        result["regret_" + name] += regret
    if keep - picked >= threshold:
        result["harm_" + name] += 1
        result["loss_" + name] += keep - picked
    if picked - keep >= threshold:
        result["help_" + name] += 1
    if len(y) > 1:
        second = sorted(y.values())[-2]
        if best - second >= threshold:
            result["unique_" + ACTION[max(y, key=y.get)]] += 1
        if best - min(y.values()) >= threshold:
            result["informative"] += 1
    return result


def local(y, selection, denom, tied=None, forced=None):
    need(denom in (SLOT_DEN, DEN) and all(type(v) is int and 0 <= v <= denom for v in y.values()))
    need(forced in (None, "failed", "repeat") and (forced is None or len(y) == 1))
    top = max(y.values())
    action = ACTION[selection]
    gain = y[selection] - y[0]
    regret = top - y[selection]
    counts = Counter(
        slots=1,
        comparisons=len(y) - 1,
        opportunities=int(len(y) > 1),
        install_eligible=int(1 in y),
        return_eligible=int(2 in y),
        best_tie=int(sum(v == top for v in y.values()) > 1),
        flat=int(len(y) > 1 and min(y.values()) == top),
        install_ties_keep=int(1 in y and y[1] == y[0]),
        return_ties_keep=int(2 in y and y[2] == y[0]),
        score_tie=int(tied is True),
        forced=int(forced is not None),
    )
    if forced:
        counts["forced_" + forced] += 1
    counts["chosen_" + action] += 1
    metrics = Counter(achieved=y[selection], keep=y[0], optimum=top, regret=regret, gain=gain)
    metrics["regret_" + action] = regret
    metrics["gain_" + action] = gain
    for label, threshold in zip(THRESHOLDS, (1, denom // 200), strict=True):
        for key, n in indicators(y, selection, threshold).items():
            bucket = metrics if key.startswith(("regret_", "loss_")) else counts
            bucket[label + "_" + key] += n
    return counts, metrics


def disagreement(ratings):
    if ratings is None:
        return None
    values = [x for x in ratings if x is not None]
    return values.count(max(values)) > 1


def card(choices, options, ratings):
    counts = Counter()
    metrics = Counter()
    for a, reward, z in zip(items(choices), options, ratings, strict=True):
        x, y = local(dict(enumerate(reward)), a, SLOT_DEN, disagreement([0, *z]))
        counts.update(x)
        metrics.update(y)
    need(counts["slots"] == SLOTS)
    return counts, metrics


class Events:
    def __init__(self):
        self.n = Counter()
        self.values = Counter()
        self.units = defaultdict(set)
        self.blocks = defaultdict(set)
        self.version = Counter()
        self.lineages = set()
        self.programs = set()

    def observe(self, b, j, actor, algorithm, tally):
        counts, metrics = tally
        self.n.update(counts)
        self.values.update(metrics)
        self.version[actor] += counts["slots"]
        self.lineages.add((b, actor))
        self.programs.add(algorithm)
        for key, n in counts.items():
            if n > 0:
                self.units[key].add(j)
                self.blocks[key].add(b)

    def summary(self, assigned):
        n = self.n
        y = self.values
        need(n["slots"] == assigned and n["opportunities"] <= assigned)
        need(y["achieved"] - y["keep"] == y["gain"] and y["optimum"] - y["achieved"] == y["regret"])
        need(sum(n["chosen_" + k] for k in ACTION) == assigned)
        for k in ("regret", "gain"):
            need(sum(y[k + "_" + name] for name in ACTION) == y[k])
        for key in THRESHOLDS:

            def count(k):
                return n[key + "_" + k]

            need(count("errors") == sum(count("error_" + k) for k in ACTION))
            need(
                count("error_keep")
                == count("missed_install") + count("missed_return") - count("missed_both")
            )
            need(
                count("harm_install") <= count("error_install")
                and count("harm_restore") <= count("error_restore")
            )
        need(n["material_errors"] <= n["any_errors"])
        return dict(
            counts=dict(n),
            numerators=dict(y),
            units={k: len(u) for k, u in self.units.items()},
            blocks={k: len(u) for k, u in self.blocks.items()},
            version=dict(self.version),
            lineages=len(self.lineages),
            distinct_programs=len(self.programs),
        )


class Taxonomy:
    """Summarize the submitted rule, the common judge and the actual installed path separately."""

    def __init__(self, scope):
        self.scope = scope
        self.groups = defaultdict(Events)

    def add(self, b, j, arm, versions, archive, ratings, book, scored):
        path = archive["paths"]["active"]
        utility = scored["scores"]["adapted"]
        active = 0
        submitted = {}
        for g in range(0, self.scope + 1):
            if g:
                row = path[g - 1]
                need(active == row[0])
                k, y = menu_outcome(g, row, utility)
                tally = local(y, k, DEN, disagreement(row[4]), row[2] if row[4] is None else None)
                self.groups[arm, "native_gate", g].observe(b, j, active, versions[active], tally)
                active = row[3]
            for name, key, t in (
                ("retrieval", "adapted", g),
                ("approval", "approval", g),
                ("native_retrieval", "adapted", active),
            ):
                sel = archive["choices"][key][t]
                if name == "native_retrieval":
                    tally = submitted[t]
                else:
                    tally = card(sel, book.unit_values(key), ratings[key][t])
                if name == "retrieval":
                    submitted[t] = tally
                need(tally[1]["achieved"] == scored["scores"][key][t])
                self.groups[arm, name, g].observe(b, j, t, versions[t], tally)

    def report(self, panels):
        out = []
        for (a, level, g), events in sorted(self.groups.items()):
            slots = panels * (1 if level == "native_gate" else SLOTS)
            result = events.summary(slots)
            out.append(dict(arm=a, level=level, generation=g, denominator=DEN * panels, **result))
        need(len(out) == 3 * (4 * self.scope + 3))
        return out
