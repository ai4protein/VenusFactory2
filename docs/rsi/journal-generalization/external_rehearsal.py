"""Synthetic end-to-end dry run. Nothing is written to a study directory."""

import sys
from random import Random
from time import monotonic

import external_protocol as p

# isort: split
# The preceding module registers the frozen evaluators before import.
import eval_rehearsal as simulation
import external_flow as flow
import external_policy as policy
import external_price as pricing
import external_rank as rank
import external_review as review
import external_sample as sample
from external_protocol import digest, need


def synthetic():
    """Create fabricated vocabulary, slot order, feature levels and postings."""
    rng = Random(230771)
    words = ["aa" + chr(97 + a) + chr(97 + b) for a in range(6) for b in range(8)]
    records, panels = {}, []
    for j in range(256):
        sequence = list(range(j * 24, (j + 1) * 24))
        panels.append({"panels": [sequence[:12], sequence[12:]]})
        for z in sequence:
            tokens = rng.choices(words, k=rng.randint(5, 16))
            records[z] = (tokens, (rng.choices(words, k=6), rng.choices(words, k=5)))
    method = "4" * 64
    orders, blocks, meta = sample.construct(method, panels, records, rng, lambda: f"{rng.getrandbits(256):064x}")
    for group in blocks.values():
        need(p.archive.payload("example.json", group))
    facts = review.verify(method, meta, panels, records, orders, blocks)
    need(facts["rebuilt_feature_values"] == 589824)
    prev = sample.authorized(method, "visible", meta, blocks["visible"])
    sample.authorized(method, "terminal", meta, blocks["terminal"], prev)
    need(len(prev[0]) == len(prev[1]) == 4096)
    return method, blocks, tuple(rng.randint(-(10**6), 10**6) for _ in range(12))


def actions_test(method):
    hidden = {
        sample.KEYS,
        *sample.ENVELOPES.values(),
        p.allocation.PANEL,
        *p.shards("terminal"),
        *p.shards("visible"),
        p.old.ORIGIN / "capacity.json",
    }
    for stage in (p.ACTIONS, p.COLD, p.CHECKED):
        allowed = set(flow.inputs_for(stage))
        need(not hidden.intersection(allowed))
        need((stage == p.CHECKED) == set(p.POLICY).issubset(allowed))
        need(p.PACKET in allowed and policy.DRAFTS in allowed)
    p.prevent([], [])
    flow.guard_test([*hidden, *p.POLICY, p.PACKET, policy.DRAFTS, p.PRIVATE / "not_present"])
    for v in ["early", "teacher", "support", "extra", "test", "unused"]:
        flow.guard_test([p.old.ORIGIN / (v + ".json")])
    need(method == "4" * 64)


def run():
    start = monotonic()

    def log(*args):
        print("fabricated", round(monotonic() - start, 2), *args, flush=True)

    actions_test("4" * 64)
    method, groups, beta = synthetic()
    packet = rank.packet(method, groups["visible"], beta)
    need(p.archive.payload("numeric.json", packet))
    synthetic_data, original = simulation.draw(4)
    authors, plans = policy.histories(synthetic_data[p.inputs.study.FIRST])
    for k in authors:
        for name in ("aims", "levers"):
            need(getattr(authors[k], name) == getattr(original[k], name))
    log("verified features and masks", 589824, "histories", len(authors))
    actions = {}
    for name, data in policy.raw_options(packet, authors, method):
        need(name not in actions)
        actions[name] = data
        log("generated", name, len(data))
    need(set(actions) == set(flow.ACTIONS))
    actual = {name: digest(data) for name, data in actions.items()}
    need(actual == policy.primary(packet, authors, method))
    read = simulation.reader(actions)
    policy.independent(packet, plans, read, method)
    log("blind replay and separate interpreter passed")
    truth = rank.truth(groups["terminal"], beta)
    tags = [["reserved" if j % 3 == 0 else "fit", j % 2] for j in p.ORDERS]
    summaries = set()
    for name, values in pricing.evaluate(authors, truth, read, tags):
        payload = p.archive.payload(name, values)
        need(name in flow.RESULTS and name not in summaries)
        summaries.add(name)
        log("graded", name, len(payload))
    need(summaries == set(flow.RESULTS))
    log("all checks passed", len(actions), len(summaries), 53, 50000)


if __name__ == "__main__":
    need(sys.argv[1:] == ["--synthetic"])
    run()
