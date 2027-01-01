"""Reconstruct the evidence, exact scores and realized costs of one four-decision review."""
from math import prod

from availability import need, pack, sha
import access_oracle as policy
import access_recompute as replay
import verify_access_score as costs

OPTIONS = costs.ACTIONS
CONTROLS = ("basic", "rich", "binned", "fixed_update", "fitted_update")
ERRORS = ("wrong_install", "false_refusal", "wrong_return", "missed_return")
POINT = 4_000_000


def terms(rule, name, values):
    pieces = []
    for coef, variables in policy.read_terms(name, rule[name]):
        amount = coef*prod(values[k] for k in variables)*1000**(2-len(variables))
        pieces.append([str(coef)+variables, amount])
    total = sum(x[1] for x in pieces)
    need(total == policy.score(rule, name, values))
    return dict(score=total, signals=values, contributions=pieces)


def credit_path(rule, past, state):
    """Replay past decisions with the current reviewer's update, even after succession."""
    memory, changes = [0, 0], []
    for inputs, action, prediction, observed in past:
        visible, _ = policy.credit(inputs, action, memory, prediction, observed)
        current = memory.copy()
        steps = {}
        for i, features in visible.items():
            calculation = terms(rule, "update", features)
            current[i-1] = policy.signed(calculation["score"], 100_000)
            steps[OPTIONS[i]] = calculation
        changes.append(dict(start=memory, updated=current, options=steps))
        memory = current
    need(memory == state)
    return changes


def decision(record, review, series, earlier, labels, rules, names, last, terminal, past):
    stack, positions, who, state, choice, predictions = record
    common = review == "common"
    actor = last if common else who
    need(who == (0 if common else stack[-1]))
    prefix = [None if k is None else series[k] for k in positions]
    t = len(earlier)
    forecasts, open_signals, best = policy.compare(prefix, earlier, t)
    need(forecasts == predictions and positions[choice] is not None)
    credit = credit_path(rules[actor], past, state)
    comparison = {}
    for k, version in enumerate(positions):
        if version is None:
            continue
        details = dict(score=0, signals={}, contributions=[])
        if k:
            signals = dict(open_signals[k], m=state[k-1], n=state[2-k])
            details = terms(rules[actor], ("", "install", "restore")[k], signals)
        previous = series[version][:t]
        comparison[OPTIONS[k]] = dict(version=names[version], past=previous, forecast=predictions[k], **details)
    expected = max(comparison, key=lambda option: comparison[option]["score"])
    need(expected == OPTIONS[choice])
    before = dict(known=earlier, stack=[names[k] for k in stack], reviewer=rules[actor]["label"],
                  credit=state, replayed_updates=credit, choices=comparison, action=expected,
                  path_action=OPTIONS[best if common else choice])
    loss = [None if p is None else costs.expense(p, labels) for p in predictions]
    issues, totals = costs.note(choice, loss)
    after = dict(observed=labels, costs={k: v for k, v in zip(OPTIONS, loss, strict=True) if v is not None},
                 gain=totals["gain"], regret=totals["regret"], mistakes=[k for k in ERRORS if k in issues])
    if terminal is not None:
        enacted, values = terminal
        need(not common and enacted == choice)
        counter = {k: v for k, v in zip(OPTIONS, values, strict=True) if v is not None}
        need(set(counter) == set(comparison))
        after["final_costs"] = counter
        after["final_gain"] = values[0]-values[choice]
    if t < 4:
        past.append((open_signals, choice, predictions, labels))
    return dict(turn=t, before=before, after=after)


def selected(cells, index, block, arm, generation):
    found = [x for x in costs.rows(cells) if int(x["journal"]) == index and int(x["block"]) == block
             and x["arm"] == arm and int(x["generation"]) == generation]
    need(len(found) == 1, "missing or repeated record")
    return found[0]


def trace(source, actual, parameters, rows, expected, cell, review):
    """Verify the complete journal digest and the selected numerical row before explaining any choice."""
    need(review in ("active", "common"))
    need(len(actual) == 4 and all(type(v) is int and v in (0, 1) for v in actual))
    i, block, gen = [int(cell[k]) for k in ("journal", "block", "generation")]
    arm = cell["arm"]
    need(0 <= block < 12 and 1 <= gen <= 5 and arm in ("paired", "displaced", "withheld"))
    need(i >= 0 and expected["index"] == i and expected["rows"] == 180)
    known = source["known"]
    programs = replay.programs(rows)
    journal = replay.reconstruct(parameters, source["x"], known, i, programs)
    raw = pack(journal)
    need(sha(raw) == expected["numerical"] and len(raw) == expected["bytes"], "different journal paths")
    row, = [r for r in journal["results"] if (r["block"], r["arm"], r["generation"]) == (block, arm, gen)]
    base, cases, fixed = replay.conventional(parameters, source["x"], known)
    metric, priced = costs.score(row, known, actual, fixed, base)
    control = dict(metric, journal=i, block=block, generation=gen, own=int(source["own"]),
                   previous=int(source["previous"]))
    need(control == {k: int(v) for k, v in cell.items() if k != "arm"}, "different recorded cost")

    history, = [rules for b, a, rules in programs if (b, a) == (block, arm)]
    first, = [x for x in rows if x["case"] == f"coverage29-{block:02}-shared-1"]
    labels = ["G"+str(k+1) for k in range(5)]
    if first["rule"] is None:
        labels[0] = "reference"
    rules = [None if r is None or k >= gen else dict(r, label=labels[k]) for k, r in enumerate(history)]
    last = max(k for k, r in enumerate(rules) if r is not None)
    if review == "common":
        names, series = CONTROLS, fixed
    else:
        names = labels
        series = [None if r is None else policy.estimate(cases, known, r)[1] for r in rules]
    end = priced.get("terminal") if review == "active" else None
    past = []
    steps = [decision(record, review, series, known[:t], known[t:t+1] if t < 4 else actual,
                      rules, names, last, None if end is None else end[t-1], past)
             for t, record in enumerate(row[review], 1)]
    observed = [r["after"]["costs"][r["before"]["action"]] for r in steps]
    need(len(steps) == 4 and sum(observed) == metric["J" if review == "common" else "E_steps"])
    if review == "active":
        need(4*observed[-1] == metric["E"])
        if end:
            need(all(r["after"]["final_costs"][r["before"]["action"]] == observed[-1] for r in steps))
    return dict(journal=i, block=block, arm=arm, generation=gen, review=review,
                numerical=expected["numerical"], latest=labels[last], terminal=actual, steps=steps,
                losses={k: metric[k] for k in ("C", "D", "A", "J", "E", "E_steps")},
                scales=dict(probability=1000, credit=1000, score=1_000_000, cost=POINT, losses=4*POINT))

def render(data):
    view = data["review"]
    head = (f"Journal group {data['journal']} | Block {data['block']} | {data['arm']} | "
            f"G{data['generation']} | {view} | Latest usable draft {data['latest']}")
    instructions = ("The chosen version reviews the next offer." if view == "active" else
                    "The past-loss rule sets the next menu. The displayed reviewer advises on this menu only.")
    lines = [head, instructions, "Lower Brier loss is better. A change must score above zero to win."]
    labels = dict(wrong_install="harmful installation", wrong_return="harmful return",
                  false_refusal="beneficial offer refused", missed_return="beneficial return missed")
    for item in data["steps"]:
        choice, result = item["before"], item["after"]
        def display(values):
            return " ".join(map(str, values))

        name = choice["action"]
        start = display(choice["known"])
        state = " ".join(f"{v/1000:+.3f}" for v in choice["credit"])
        lines += ["", f"Step {item['turn']} | Known flags [{start}] | Reviewer {choice['reviewer']} | "
                  f"Credit for install and return [{state}]",
                  f"Stack {' > '.join(choice['stack'])} | Action {name}"]
        if view == "common":
            lines.append("Action used to advance the menu "+choice["path_action"])
        lines.append("Action    Version           Score         Forecasts                 Next loss     Final loss")
        for k, option in choice["choices"].items():
            present = "*" if name == k else " "
            values = " ".join(f"{v/1000:.3f}" for v in option["forecast"])
            expense = result["costs"][k]/POINT
            endpoint = (f"{result['final_costs'][k]/POINT:.8f}" if "final_costs" in result else "n/a")
            lines.append(f"{present}{k:9}{option['version']:16}{option['score']/1e6:12.6f}    {values:24}"
                         f" {expense:12.8f}   {endpoint:>12}")
        lines.append(f"Observed [{display(result['observed'])}] | Gain over keeping {result['gain']/POINT:+.8f}"
                     f" | Regret {result['regret']/POINT:.8f}")
        if result["mistakes"]:
            lines.append("At the 0.001 threshold | "+", ".join(labels[k] for k in result["mistakes"]))
    lines.append("")
    if view == "active":
        lines.append(f"Terminal Brier loss {data['losses']['E']/(4*POINT):.8f}")
        if data["generation"] == 5:
            lines.append("Final loss uses one forced choice followed by the ordinary review procedure.")
    else:
        lines.append(f"Mean common-menu Brier loss {data['losses']['J']/(4*POINT):.8f}")
    lines.append("Journal path SHA-256 "+data["numerical"])
    return "\n".join(lines)
