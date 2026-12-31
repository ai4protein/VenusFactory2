"""Check held choices with an independent algorithm before opening any outcomes."""
from collections import defaultdict
from fractions import Fraction
import sys

import assess_panels as a
import frozen_panel as f
import index_inputs as i
import independent_reader as second
import recount
from decision_trace import need


def trace(blocks, fit, controls, pairs, layout, collect):
    """No target annotation argument. Rebuild all numerical records and overlap bounds."""
    priors = {}
    training = [(row.document.vectors, row.mask) for row in fit]
    coefficients = [row.weights for row in controls]
    results = []
    limits = defaultdict(list)
    count = 0
    for b, block in enumerate(blocks):
        menus = [[v.export() if v else None for v in menu] for menu in block.menus]
        for menu in menus:
            need(set(menu[0]) == set(second.BASE))
            need(all(sorted(menu[0][k].split()) == sorted(v.split()) for k, v in second.BASE.items()))
        for menu in menus:
            for rule in menu:
                if rule and rule["rank"] not in priors:
                    priors[rule["rank"]] = second.fitting_precision(rule["rank"], training)
        observed = []
        for k, (support, target) in sorted(pairs.items()):
            copy = second.read_only(menus, priors, support.document.vectors, support.mask,
                                    target.vectors, coefficients)
            columns = recount.comparison(recount.selections(copy))
            need(list(columns) == list(a.c.NAMES))
            values = tuple(columns.values())
            copy["bounds"] = values
            limits[k].append(values)
            observed.append(copy)
            count += 1
        data = i.pack(observed)
        collect(b, data)
        results.append(i.sha(data))
    ceilings = {}
    for group, (positions, frame) in layout.items():
        groups = defaultdict(list)
        for p, identifier in zip(positions, frame.venues, strict=True):
            groups[identifier].append(p)
        estimates = []
        for col in range(32):
            avg = sum(Fraction(sum(v[col] for k in g for v in limits[k]), len(g))
                      for g in groups.values()) / (len(blocks) * len(groups) * 384)
            estimates.append(avg)
        ceilings[group] = estimates
    return results, ceilings, count


def validate(ceiling, report):
    need(set(ceiling) == set(report) == set(a.ORDER))
    for name, estimates in ceiling.items():
        for label, estimate, stored in zip(a.c.NAMES, estimates, report[name]["comparisons"], strict=True):
            need(label == stored["test"] and stored["absolute_limit"] == float(estimate))
            need(estimate == Fraction(stored["numerator"], stored["denominator"]))
            strict = label in ("S_change", "F_change", "L_change", "N_vs_static")
            need(stored["insufficient"] == (estimate < Fraction(1, 200) if strict else estimate == 0))


def verify(key, create):
    if create:
        f.h.client.a.clear((f.REVIEW, f.ENDPOINT, f.FINAL, f.label_path("endpoints")))
        route = key
    else:
        route = f.document(f.REVIEW, key)["routes"]
    submitted = a.route_seal(route)
    inputs = f.support_inputs(submitted["support"])

    def compare(writer, value):
        path = a.storage(f"writer-{writer:02}.json")
        need(i.read(path, submitted["digests"][writer]) == value, "independent replay differs")
        print("independent block", writer, i.sha(value), flush=True)

    copies, estimates, n = trace(*inputs, compare)
    need(copies == submitted["digests"] and n == submitted["cases"] == 2712)
    validate(estimates, f.document(i.HERE / "scope.json", submitted["public"]["scope.json"]))
    summary = dict(routes=route, identical=True, episodes=submitted["cases"], verified=n,
                   paths_per_case=189, turns=5, bounds=n * 32, checked_digests=copies)
    i.store(f.REVIEW, i.pack(summary), create)
    print("verified", n, i.sha(i.pack(summary)), flush=True)


def recount_results(key):
    summary = f.document(f.FINAL, key)
    route, masks = f.targets(summary["targets"])
    need(route == summary["decisions"] and set(summary["public"]) == set(a.EFFECTS))
    choices = a.route_seal(route)
    def cases():
        ids = sorted(masks)
        for n, digest in enumerate(choices["digests"]):
            data = f.document(a.storage(f"writer-{n:02}.json"), digest)
            yield dict(zip(ids, data, strict=True))

    results, curves, _, cells = (f.document(i.HERE / k, summary["public"][k]) for k in a.EFFECTS)
    for name, (positions, frame) in f.groups().items():
        count = recount.countercheck(cases(), masks, positions, frame, cells[name],
                                     curves["panels"][name], results["assessments"][name])
        print(name, count, "mean pairs confirmed with all crossed cells", flush=True)


def run(args):
    need(len(args) == 2 and f.h.client.a.hexadecimal(args[1]))
    if args[0] == "--recount":
        recount_results(args[1])
        return
    need(args[0] in ("--review", "--check-review"))
    verify(args[1], args[0] == "--review")


if __name__ == "__main__":
    run(sys.argv[1:])
