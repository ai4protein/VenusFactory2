"""Independent replay of lag-transfer effects from in-memory public summaries.

Two arguments check the aggregates and internal identities. Passing the panel
bank also identifies the losses for each action. Passing the pilot as well
checks checkpoint identity and the stage-specific availability of history.
"""
from fractions import Fraction as Q
from hashlib import sha256
from itertools import combinations, product
import json

from second_gate import decide


_ARMS = ("linked", "masked", "reassigned")
_MODES = ("full", "cold", "executed", "reassigned")
_STAGES = ("entry", "keep")
_ERRORS = ("missed", "harmful_trial", "premature", "harmful_keep")
_METHODS = ("q", "journal", "weekday", "recent", "combined", "selector", "eb")
_PERIODS = (6, 7, 10, 11, 14, 15, 18, 19)
_START = {s: ["add", "u", ["mul", "n", "avg"]] for s in _STAGES}
_BASES = {"initial": _START, "fixed": dict(entry="u", keep="u"),
          "accept": dict(entry=1, keep=1), "refuse": dict(entry=0, keep=0),
          "withdraw": dict(entry=1, keep=0), "joint": None}


def _wire(x):
    return (json.dumps(x, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n").encode()


def _id(x):
    return sha256(_wire(x)).hexdigest()


def _check(valid, label):
    if not valid:
        raise ValueError(label)


def _same(actual, expected, label):
    _check(_wire(actual) == _wire(expected), label)


def _mean(values):
    values = tuple(values)
    return sum(values, Q()) / len(values)


def _metrics(window):
    """Recover a residual Gram matrix and score sums of four residual vectors."""
    n, errors = window["n"], window["errors"]
    _check(type(n) is int and n > 0 and len(errors) == 7, "window size")
    divisor = n * 10**8
    rates = {k: Q(errors[0] - v, divisor) for k, v in zip(_METHODS, errors)}
    dots = {(i, i): v for i, v in enumerate(errors[:5])}
    for (i, j), dist in zip(combinations(range(5), 2), window["distances"], strict=True):
        twice = errors[i] + errors[j] - dist
        _check(0 <= twice and not twice % 2 and twice**2 <= 4*errors[i]*errors[j],
               "inconsistent residual products")
        dots[i, j] = dots[j, i] = twice // 2
    gains = {}
    for flags in product((False, True), repeat=4):
        indices = [j if active else 0 for j, active in enumerate(flags, 1)]
        square = sum(dots[i, j] for i in indices for j in indices)
        gains[flags] = Q(16*errors[0] - square, 16*divisor)
    rates["mixture"] = gains[(True,)*4]
    return rates, gains


def _inputs(windows):
    _check(len(windows) == 20, "calendar length")
    rates, gains = zip(*map(_metrics, windows))
    sizes = [windows[i]["n"] for i in _PERIODS]
    forecasts = {k: _measure([rates[i][k] for i in _PERIODS], sizes) for k in rates[0]}
    # Every continuation mask is a subset of the trial mask.
    ceiling = [max((vb+vc)/2 for b, vb in gains[i].items() for c, vc in gains[i+1].items()
                   if all(not kept or entered for kept, entered in zip(c, b)))
               for i in _PERIODS[::2]]
    waves = [tuple(tuple(rates[t][k] for t in range(i, i+4)) for k in _METHODS[1:5])
             for i in range(0, 20, 4)]
    return sizes, forecasts, ceiling, waves, gains


def _measure(values, sizes):
    return dict(value=str(_mean(values)),
                weighted=str(sum(n*v for n, v in zip(sizes, values, strict=True))/sum(sizes)))


def _joint(past, x, y, b):
    # The older statistical supervisor gives one vote to each represented wave.
    e, k = (x+y)/2, (x+y+b)/3
    for previous in past:
        rows = [r for r in previous if r[0] == (x+y > 0)]
        if rows:
            e += _mean((trial + held*c)/2 for _, _, held, trial, c in rows)
        matched = [r[4] for r in rows if (r[3] > 0) == (b > 0)]
        if matched:
            k += _mean(matched)
    return e > 0, k > 0


def _replay(program, waves, mode):
    past, actions, forced = [], "", ""
    for wave_id, wave in enumerate(waves):
        visible = tuple(r for w in past for r in w) if mode != "cold" else ()
        by_signal = sorted(range(4), key=lambda i: sum(wave[i][:2]))
        next_wave = []
        for i, (x, y, b, c) in enumerate(wave):
            if program is None:
                enter, keep = _joint(past, x, y, b)
            elif mode == "executed":
                tried = tuple(r for r in visible if r[1])
                held = tuple(r for r in tried if r[2])
                enter = decide(program, tried, x, y, b)[0]
                keep = decide(program, held, x, y, b)[1]
            else:
                enter, keep = decide(program, visible, x, y, b)
            if wave_id:
                actions += "R" if not enter else "A" if keep else "W"
                forced += str(int(keep))
            if mode == "reassigned":
                # Factual current scores, synthetic past. Recompute the vote
                # before storing it because the donated trial can change keep.
                b, c = wave[by_signal[3-by_signal.index(i)]][2:]
                enter, keep = decide(program, visible, x, y, b)
            next_wave.append((x+y > 0, enter, keep, b, c))
        past.append(next_wave)
    return actions, forced


def _account(actions, forced, waves):
    errors = dict.fromkeys(_ERRORS, 0)
    regret = [Q()] * 4
    values, limits = [], []
    for action, flag, (_, _, b, c) in zip(actions, forced, sum(waves[1:], ()), strict=True):
        target = (b + (flag == "1")*c)/2
        best_trial = max(b, b+c)/2
        values.append({"A": (b+c)/2, "W": b/2, "R": Q()}[action])
        limits.append(max(Q(), best_trial))
        regret[0] += (action == "R") * max(Q(), best_trial)
        regret[1] += (action != "R") * max(Q(), -best_trial)
        regret[2] += (action == "W") * max(Q(), c)/2
        regret[3] += (action == "A") * max(Q(), -c)/2
        errors["missed"] += action == "R" and target > 0
        errors["harmful_trial"] += action != "R" and target < 0
        errors["premature"] += action == "W" and c > 0
        errors["harmful_keep"] += action == "A" and c < 0
    return values, dict(actions=actions, forced=forced, gain=str(sum(values)),
                        ceiling=str(sum(limits)), regret=list(map(str, regret)), **errors)


def _check_score(row, inputs, expected, ceiling):
    losses = row["losses"]
    actions, forced = losses["actions"], losses["forced"]
    _check(len(actions) == len(forced) == 16 and all(a+k in ("A1", "W0", "R1", "R0")
           for a, k in zip(actions, forced)), "invalid decision")
    if expected is not None:
        _same((actions, forced), expected, "history or forced vote")
    scores = list(map(Q, row["windows"]))
    _check(len(scores) == 8 and Q(row["value"]) == _mean(scores) <= ceiling,
           "window mean or ceiling")
    _check(Q(losses["gain"]) == 16*Q(row["proposal"]) and
           sum(map(Q, losses["regret"])) + Q(losses["gain"]) == Q(losses["ceiling"]),
           "proposal denominator or regret")
    if inputs is None:
        return None
    sizes, _, _, waves, gains = inputs
    factual = []
    for i, t in enumerate(_PERIODS):
        active = "AW" if i % 2 == 0 else "A"
        flags = tuple(a in active for a in actions[4*(i//2):4*(i//2+1)])
        factual.append(gains[t][flags])
    values, account = _account(actions, forced, waves)
    _same(row, dict(**_measure(factual, sizes), windows=list(map(str, factual)),
                    losses=account, proposal=str(_mean(values))), "joint loss or prediction errors")
    return values


def _check_contrast(rule, mode, pay):
    a, b = (rule["results"][m] for m in ("full", mode))
    contrast = rule["comparisons"][mode]
    delta = [Q(x)-Q(y) for x, y in zip(a["windows"], b["windows"])]
    _check(Q(contrast["probability_gain"]) == _mean(delta)
           and contrast["windows_help"] == sum(x > 0 for x in delta)
           and contrast["windows_harm"] == sum(x < 0 for x in delta), "paired windows")
    indices = {"entry": [], "keep": []}
    for i, (x, y) in enumerate(zip(a["losses"]["actions"], b["losses"]["actions"])):
        if x != y:
            indices["entry" if "R" in (x, y) else "keep"].append(i)
    for stage, pos in indices.items():
        item = contrast[stage]
        _check(item["changes"] == len(pos) and
               0 <= item["help"] + item["harm"] <= len(pos), "stage attribution")
        if pay["full"] is not None:
            d = [pay["full"][j]-pay[mode][j] for j in pos]
            _same(item, dict(changes=len(d), help=sum(x > 0 for x in d),
                             harm=sum(x < 0 for x in d), total=str(sum(d))), "stage effect")
    _check(sum(Q(contrast[s]["total"]) for s in _STAGES) ==
           Q(a["losses"]["gain"]) - Q(b["losses"]["gain"]), "stage total")


def _check_panel(panel, inputs, programs):
    ceiling = Q(panel["ceiling"])
    _check(ceiling == _mean(map(Q, panel["by_wave"])) and len(panel["by_wave"]) == 4,
           "ceiling denominator")
    _check(panel["rules"].keys() == programs.keys() and panel["gates"].keys() == _BASES.keys(),
           "missing checkpoints or controls")
    _check(set(panel["forecasts"]) == {*_METHODS, "mixture"}, "forecasters")
    if inputs is not None:
        sizes, forecasts, limits, waves, _ = inputs
        _same(panel["forecasts"], forecasts, "forecast loss")
        _same(panel["by_wave"], list(map(str, limits)), "legal-action bound")
        _same(panel["denominator"], sum(sizes), "record denominator")
    for name, program in _BASES.items():
        expected = _replay(program, waves, "full") if inputs is not None else None
        _check_score(panel["gates"][name], inputs, expected, ceiling)
    for key, program in programs.items():
        rule = panel["rules"][key]
        pay = {}
        for mode in _MODES:
            expected = (_replay(program, waves, mode)
                        if inputs is not None and program is not None else None)
            pay[mode] = _check_score(rule["results"][mode], inputs, expected, ceiling)
            if mode != "full":
                _check_contrast(rule, mode, pay)


def _cell(panel, paths, seq, metric):
    # Compute all contrasts locally before averaging. This preserves repeated
    # checkpoints even when multiple sequences installed an identical program.
    controls = {group + "-" + name: Q(row[metric]) for group in ("forecasts", "gates")
                for name, row in panel[group].items()}
    scores = {}
    for arm in _ARMS:
        for g, key in enumerate(paths[f"{seq}-{arm}"]):
            results = panel["rules"][key]["results"]
            score = {m: Q(results[m][metric]) for m in _MODES}
            score["over_cold"] = score["full"] - score["cold"]
            score["over_reassigned"] = score["full"] - score["reassigned"]
            scores[arm+str(g)] = score
    final = scores["linked5"]["full"]
    differences = {"vs-"+name: final-v for name, v in controls.items()}
    for arm in ("masked", "reassigned"):
        differences["vs-"+arm] = final - scores[arm+"5"]["full"]
    for a, b in ((1, 3), (3, 5)):
        for label in ("full", "over_cold", "over_reassigned"):
            differences[f"{a}-{b}-{label}"] = scores[f"linked{b}"][label]-scores[f"linked{a}"][label]
    return dict(comparators=controls, scores=scores, differences=differences)


def _reduce(rows, weights):
    if isinstance(rows[0], dict):
        return {k: _reduce([r[k] for r in rows], weights) for k in rows[0]}
    return str(sum(w*x for w, x in zip(weights, rows)) / sum(weights))


def _deletion(cells):
    minima, failures = {}, {}
    for axis, label in enumerate(("panels", "sequences")):
        groups = sorted({key[axis] for key in cells})
        minima[label] = {}
        if len(groups) > 1:
            for name in cells[0, 0]:
                totals = [sum(v[name] for key, v in cells.items() if key[axis] == j)
                          for j in groups]
                # The worst deletion removes the largest signed contribution.
                remain = len(cells) - len(cells)//len(groups)
                minima[label][name] = str((sum(totals)-max(totals))/remain)
        failures[label] = sorted(k for k, v in minima[label].items() if Q(v) <= 0)
    robust = len(cells) > 3 and not any(failures.values())
    return dict(minimum=minima, nonpositive=failures, robust=robust)


def _support(panels, paths, g, mode):
    # Count each affected panel once even if every writing sequence changed.
    cases = [(i, p["rules"][paths[f"{s}-linked"][g]]) for i, p in enumerate(panels)
             for s in range(3)]
    effects = [(i, item["comparisons"][mode]) for i, item in cases]
    errors = {name: sum(r["results"]["full"]["losses"][name] for _, r in cases)
              for name in _ERRORS}
    windows = {k: sum(x["windows_"+k] for _, x in effects) for k in ("help", "harm")}
    affected = {s: len({i for i, x in effects if x[s]["help"] + x[s]["harm"] > 0})
                for s in _STAGES}
    switches = {s: {k: sum(x[s][k] for _, x in effects) for k in ("changes", "help", "harm")}
                for s in _STAGES}
    return dict(panels=affected, windows=windows, errors=errors, switches=switches)


def _summary(transfer):
    panels, paths = transfer["panels"], transfer["paths"]
    n = len(panels)
    scores = {}
    for metric in ("value", "weighted"):
        cells = {(i, s): _cell(p, paths, s, metric)
                 for i, p in enumerate(panels) for s in range(3)}
        if metric == "value":
            deletion = _deletion({k: c["differences"] for k, c in cells.items()})
        weights = [panels[i]["denominator"] if metric == "weighted" else 1 for i, _ in cells]
        scores[metric] = _reduce(list(cells.values()), weights)
    short = sorted(k for k, v in scores["value"]["differences"].items() if Q(v) < 10)
    support = {f"{g}-{m}": _support(panels, paths, g, m) for g in (1, 3, 5) for m in _MODES[1:]}
    bound = _mean(Q(p["ceiling"]) for p in panels)
    best = max(map(Q, scores["value"]["comparators"].values()))
    return dict(input=_id(transfer), panels=n, scored=sum(p["denominator"] for p in panels),
                bound=str(bound), headroom=str(bound-best), estimates=scores, below_margin=short,
                support=support, deletion=deletion, enough_panels=n >= 8,
                encouraging=n >= 8 and not short and deletion["robust"])


def verify(transfer, estimates, bank=None, pilot=None):
    """Raise ValueError on any discrepancy. Only supplied dictionaries are used."""
    try:
        panels, paths = transfer["panels"], transfer["paths"]
        _check(panels and set(paths) == {f"{s}-{a}" for s in range(3) for a in _ARMS},
               "panel or path coverage")
        _check(all(len(v) == 6 and v[0] == _id(_START) for v in paths.values()), "paths")
        programs = {key: None for chain in paths.values() for key in chain}
        programs[_id(_START)] = _START
        if pilot is not None:
            _check(not pilot["stopped"] and _id(pilot) == transfer["pilot"], "pilot source")
            for name, chain in paths.items():
                rules = [_START] + [r["installed"] for r in pilot["paths"][name]["path"]]
                _same(chain, list(map(_id, rules)), "installed checkpoint")
                programs.update(zip(chain, rules))
        if bank is not None:
            _check(_id(bank) == transfer["panel_source"] and len(bank["panels"]) == len(panels),
                   "panel source")
        for i, panel in enumerate(panels):
            inputs = _inputs(bank["panels"][i]["windows"]) if bank is not None else None
            _check_panel(panel, inputs, programs)
        expected = _summary(transfer)
        _check(expected.keys() == estimates.keys(), "summary fields")
        for k, v in expected.items():
            _same(estimates[k], v, "mismatch in " + k)
    except (KeyError, TypeError, IndexError, AttributeError, ZeroDivisionError) as exc:
        raise ValueError("Invalid transfer or estimates") from exc
    return True
