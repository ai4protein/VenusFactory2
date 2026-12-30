"""Independent contrasts and resampling using two successive marginal products."""
import numpy as np

from rank_data import need

UNIT = 1663200
MINIMUM = {"judgment_change", "benefit_change", "active_change"}


def independent(data):
    def x(metric, generation=5, group="matched"):
        return data[group, metric, generation]

    def benefit(g, h="matched"):
        return x("judge", g, h) - x("judge_empty", g, h)

    entries = {
        "judgment_change": x("judge") - x("judge", 1),
        "benefit_change": benefit(5) - benefit(1),
        "delayed_value": benefit(5), "delayed_alignment": x("judge") - x("judge_shift"),
        "active_change": x("native") - x("native", 0),
        "fewer_flat_audits": x("flat_first") - x("flat"),
    }
    for arm in ("rotated", "withheld"):
        for code in ("judge", "judge_empty", "native", "draft"):
            need(np.array_equal(x(code, 1), x(code, 1, arm)))
        entries["benefit_vs_"+arm] = benefit(5) - benefit(5, arm)
        entries["judgment_vs_"+arm] = x("judge") - x("judge", 5, arm)
        entries["active_vs_"+arm] = x("native") - x("native", 5, arm)
    for g in range(2, 6):
        entries["benefit_step_"+str(g)] = benefit(g) - benefit(g-1)
    for name in ("accept", "prior", "audit", "start", "no_return", "shift", "empty"):
        entries["active_vs_"+name] = x("native") - x("native_"+name)
    for name in ("prior", "audit", "first", "fixed"):
        entries["judge_vs_"+name] = x("judge") - x("judge_"+name)
    for name in ("first", "fixed"):
        entries["native_vs_"+name] = x("native") - x("native_"+name)
    for name in ("bm25", "character", "cosine", "stem", "ridge"):
        entries["active_vs_"+name] = x("native") - x(name)
    need(len(entries) == 34)
    return entries


def scenarios(values, draws=50000):
    """Resample journal totals first, then use indexed writer counts to take the cross."""
    k, b, n = values.shape
    need(b == 12 and k == 34 and 2 <= n <= 384)
    need(values.dtype == np.int64 and np.max(np.abs(values)) <= 4*UNIT)
    out = np.empty((3, k, draws), dtype=np.int64)
    writers = np.random.Generator(np.random.PCG64(307294))
    journals = np.random.Generator(np.random.PCG64(307295))
    vec = values.reshape(k*b, n).astype(np.float64)
    for start in range(0, draws, 125):
        count = min(125, draws-start)
        stop = start+count
        member = writers.integers(0, b, size=(count, b))
        selected = journals.integers(0, n, size=(count, n))
        m = np.equal(member[:, :, None], np.arange(b)).sum(axis=1).T
        g = np.zeros((n, count), dtype=np.float64)
        np.add.at(g, (selected.T, np.arange(count)), 1.0)
        projected = (vec @ g).reshape(k, b, count)
        out[0, :, start:stop] = values.sum(axis=2)[:, member].sum(axis=2)
        out[1, :, start:stop] = projected.sum(axis=1)
        out[2, :, start:stop] = (projected*m[None, :, :]).sum(axis=1)
    return out


def verify(data, actual, simulations, report):
    terms = independent(data)
    entries = report["effects"]
    need(tuple(report[k] for k in ("comparisons", "draws", "seed", "lower_index")) ==
         (34, 50000, 307294, 73))
    need(report["bounds"] == [1250, 48749])
    need(len(entries) == len(terms) == len({z["effect"] for z in entries}))
    test = np.stack([terms[r["effect"]] for r in entries])
    need(np.array_equal(test, actual))
    independent_draws = scenarios(test)
    need(np.array_equal(simulations, independent_draws))
    categories = {}
    for i, record in enumerate(entries):
        x = test[i]
        name = record["effect"]
        n = x.shape[1]
        need(x.shape == (12, report["journals"]))
        total = sum(int(v) for v in x.ravel())
        denominator = 12*n*UNIT
        need(total == record["numerator"] and denominator == record["denominator"])
        bounds = {}
        for j, key in enumerate(("writers", "journals", "joint")):
            chosen = np.partition(independent_draws[j, i], [73, 1250, 48749])
            bounds[key] = [int(chosen[v]) for v in (1250, 48749, 73)]
        need(bounds == record["intervals"])
        drops = [min(int(np.delete(x, index, axis=axis).sum()) for index in range(size))
                 for axis, size in enumerate((12, n))]
        need(drops == record["omitted_worst"])
        positive = all(row[2] > 0 for row in bounds.values()) and all(v > 0 for v in drops)
        material = name not in MINIMUM or total*200 >= denominator
        need(record["threshold"] == 5*int(name in MINIMUM))
        need(positive == record["directional"] and material == record["magnitude"])
        need((positive and material) == record["passes"])
        categories.setdefault(record["group"], []).append(positive and material)
    need(report["criteria"] == {key: all(v) for key, v in categories.items()})
    need(report["all_groups"] == all(report["criteria"].values()))
    return dict(cells=int(actual.size), resamples=int(simulations.size),
                deletions=(12+test.shape[-1])*34)
