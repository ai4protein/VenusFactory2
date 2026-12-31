"""Publish conditional mechanism tables only after locking the primary comparisons."""
from collections import Counter
import sys
import attribution as m
import hybrid_decisions as h
import outcome_analysis as original
from rank_data import ROOT, np, need

a, o, flow = h.a, m.o, h.flow
TABLES = tuple(ROOT/name for name in (
    "evidence_choice.csv", "component_credit.csv", "controller_age.csv",
    "combination_values.csv", "component_by_writer.csv"))
PUBLICATION = ROOT/"mechanisms.lock"


def mean(num, den):
    return f"{int(num)/int(den):.9f}"


def pool_counter(items, field, key):
    result = Counter()
    for block in items:
        result.update(block[field][key])
    return result


def rows(items, n):
    need(len(items) == 12)
    audits, components, times, coalitions, writers = [], [], [], [], []
    population = n*len(items)
    weight = 6*m.SCALE
    for arm in h.ARMS:
        for g in range(6):
            observed = Counter()
            for x, y in ((0, 0), (0, 1), (1, 0), (1, 1)):
                child = pool_counter(items, 0, (arm, g, x, y))
                observed.update(child)
                audits.append((arm, g, x, y, *(child[name] for name in m.COUNTS),
                               mean(child["net"], m.SCALE*population),
                               mean(child["interaction"], m.SCALE*population)))
            need(observed["decisions"] == 5*population)
            if g == 0:
                continue
            per_turn = Counter()
            for authority in range(g):
                value = pool_counter(items, 2, (arm, g, authority))
                per_turn.update(value)
                times.append((arm, g, authority, *(value[k] for k in o.ELIGIBLE)))
            need(per_turn["decisions"] == population)

            values = np.stack([b[3][arm, g] for b in items])
            need(values.shape == (12, 8, n))
            for mask in range(8):
                total = int(values[:, mask].sum())
                coalitions.append((arm, g, mask, population, total, mean(total, population*m.SCALE)))
            contributions = []
            for name in h.LABELS:
                key = arm, g, name
                changed = [b[1][key][0] for b in items]
                amount = np.stack([b[1][key][1] for b in items])
                need(amount.shape == (12, n))
                contributions.append(amount)
                summary = o.distribution(amount)
                need(sum(summary[:3]) == population)
                need(summary[3]+summary[4] == summary[5])
                components.append((arm, g, name, sum(changed), population, *summary,
                                   *(mean(x, population) for x in summary[:3]),
                                   *(mean(x, population*weight) for x in summary[3:])))
                for block, unit in enumerate(amount):
                    stats = o.distribution(unit)
                    writers.append((arm, g, name, block, changed[block], n,
                                    *stats, mean(stats[-1], n*weight)))
            need(np.array_equal(sum(contributions), 6*(values[:, 7]-values[:, 0])))
    return audits, components, times, coalitions, writers


def tables(items, n):
    headers = (
        ("history", "generation", "first_flat", "selected_flat", *m.COUNTS,
         "mean_net_contribution", "mean_interaction_contribution"),
        ("history", "generation", "component", "changed_blocks", "cells", *m.MARGINS,
         "gain_fraction", "loss_fraction", "tie_fraction", "mean_positive", "mean_negative", "mean_net"),
        ("history", "generation", "incumbent", *o.ELIGIBLE),
        ("history", "generation", "mask", "cells", "units", "mean"),
        ("history", "generation", "component", "block", "changed", "cells", *m.MARGINS, "mean_net"))
    expected = (72, 45, 45, 120, 540)
    result = {}
    for name, labels, records, count in zip(TABLES, headers, rows(items, n), expected, strict=True):
        need(len(records) == count)
        result[name] = o.csv_file(labels, records)
    return result


def produce(pin):
    decision = a.read(a.FINAL, pin)
    need(decision["files"] == {f.name: a.fp(f) for f in original.OUTPUTS})
    stages = flow.chain(a.OPEN, decision["endpoint"])
    flow.verified_tracks(stages)
    need(stages[a.OPEN]["files"] == a.fixed(a.verify_set("endpoint")))
    bound = a.fp(a.VERIFIED)
    h.verify_manifest(bound)
    choices, ref, _, _, bank = flow.inputs()
    held = flow.Endpoint(flow.q.stage("endpoint"))
    need(bank.n == held.n == decision["journals"])
    prior, strict, _ = original.audiences()
    blocks = []
    counts = {}
    for b, filename in enumerate(h.FILES):
        full, grouped = h.block_inputs(b, choices, bank)
        actions = h.read_actions(a.read(filename), b, bank.n, bound)
        primary = o.assigned(choices, b, ref, held, full)
        need(original.CELLS[b].read_bytes() == o.cells(b, primary[0], prior, strict))
        for key, summary in primary[1].items():
            if key not in counts:
                counts[key] = Counter()
            counts[key].update(summary)
        blocks.append(m.measure(b, choices, grouped, full, actions, ref, held, primary))
    need(o.opportunity_table(counts) == (ROOT/"opportunities.csv").read_bytes())
    return tables(blocks, bank.n), dict(primary=pin, replay=a.fp(h.SECOND), journals=bank.n,
                                       blocks=len(blocks), scale=m.SCALE, component_scale=6*m.SCALE)


def main(args):
    need(len(args) == 2 and args[0] in ("--write", "--check") and a.hexadecimal(args[1]))
    create = args[0] == "--write"
    inputs = [*flow.base_files(), *flow.SEQUENCE, *h.traces.TRACKS, *a.phases(("support", "endpoint")),
              *original.OUTPUTS, a.FINAL, h.FIRST, h.SECOND, *h.FILES, *h.SPEC]
    outputs = [*TABLES, PUBLICATION]
    if create:
        a.clear(outputs)
    else:
        inputs.extend(outputs)
    sys.addaudithook(a.guard(inputs, outputs if create else []))
    flow.examine((flow.log.LOG, a.SHARDS/"questions_endpoint_00.json"))
    pin = args[1] if create else a.read(PUBLICATION, args[1])["primary"]
    data, facts = produce(pin)
    for f, body in data.items():
        if create:
            with f.open("xb") as stream:
                stream.write(body)
        need(f.read_bytes() == body)
    facts["files"] = a.fixed(TABLES)
    if create:
        a.write(PUBLICATION, facts)
    need(a.read(PUBLICATION) == facts)
    print(args[0], a.fp(PUBLICATION), facts["journals"], facts["blocks"])


if __name__ == "__main__":
    main(sys.argv[1:])
