"""Predict with two interpreters and two methods of integrating the 16 possible histories."""
from pathlib import Path

from source import require, encoded
from study_runtime import audit_policy as p, feedback, SERIES
import routing
import terminal_paths as main
import verify_terminal as second
import observation_response as response


for module in (main, second, response):
    require(Path(module.__file__).resolve().parent == SERIES)


def histories(public):
    """Verify parentage by traversing the launch order and also by block."""
    sequence = [label for g in routing.ROUNDS for group in routing.groups(g) for label in group]
    require(sequence == [r["case"] for r in public] and len(set(sequence)) == 153)
    programs, versions = {}, {}
    for r in public:
        case, content = r["case"], r["rule"]
        b, a, g = routing.decode(case)
        require(r["status"] == ("invalid_expression" if content is None else "valid"))
        programs[case] = None if content is None else p.Rule.parse(content)
        if content is not None:
            require(programs[case].export() == content)
        versions[case] = tuple(programs[k] for k in [*routing.predecessors(b, a, g), case])
        require(len(versions[case]) == g)
    alt = {r["case"]: None if r["rule"] is None else second.alg.canonical(r["rule"]) for r in public}
    expected = {}
    for number in range(9):
        first = f"alert36-{number:02}-shared-1"
        expected[first] = (alt[first],)
        for arm in ("ordinary", "withheld", "matched", "displaced"):
            previous = first
            for generation in range(2, 6):
                label = f"alert36-{number:02}-{arm}-{generation}"
                expected[label] = (*expected[previous], alt[label])
                previous = label
    require(expected == {k: tuple(v.export() if v else None for v in row) for k, row in versions.items()})
    return versions, expected


def adjusted(episode, recipe, forecasts, *, alternate):
    """Check that one of the sixteen predictions exactly reproduces the actual forecast."""
    if alternate:
        cold, estimates, blind = response.using_oracle(episode, second.fallback(recipe))
    else:
        cold, estimates, blind = response.using_scientist(episode, feedback.current(recipe))
    values, _ = response.check(episode, forecasts, cold, estimates, blind)
    require(values[:2] == [forecasts["C"], forecasts["D"]])
    return estimates, values[2]


def project(item, versions):
    fixed, menu = main.forecasts(item.episode)
    programs = {}
    for name, rules in versions.items():
        path = main.decisions(item.episode, rules, cross=False)
        probs = path["forecasts"]
        path["patterns"], probs["K"] = adjusted(item.episode, rules, probs, alternate=False)
        programs[name] = path
    return dict(subject=item.field, index=item.number, period=item.period,
                fixed=fixed, comparison=menu, programs=programs)


def verify(item, backup, row):
    """Check the four actions and memory values even for procedures that lose."""
    require(set(row) == {"subject", "index", "period", "fixed", "comparison", "programs"})
    require((row["subject"], row["index"], row["period"]) == (item.field, item.number, item.period))
    fixed, menu = second.fixed(item.number, item.episode)
    require(row["fixed"] == fixed and row["comparison"] == menu)
    require(set(row["programs"]) == set(backup))
    for name, rules in backup.items():
        other = second.compute(item.number, item.episode, rules, False)
        forecasts = other["forecasts"]
        other["patterns"], forecasts["K"] = adjusted(item.episode, rules, forecasts, alternate=True)
        require(encoded(other) == encoded(row["programs"][name]), "different probability or reviewer path")
