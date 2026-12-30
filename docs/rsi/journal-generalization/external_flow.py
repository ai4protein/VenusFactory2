"""Compute one stage per process or reproduce public evidence without writing."""

import sys

import external_protocol as p

# isort: split
# The preceding module registers the frozen evaluators before import.
import external_policy as policy
import external_price as pricing
import external_rank as rank
import external_review as review
import external_sample as sample
from external_protocol import digest, need, pack

STAGES = (p.MASK, p.REVIEW, p.OBS, p.ACTIONS, p.COLD, p.CHECKED, p.RELEASE, p.FINAL)
ACTIONS = tuple(v.name for v in p.POLICY)
RESULTS = tuple(v.name for v in p.OUTPUT)


def chain(last, token):
    need(last in STAGES)
    stop = STAGES.index(last)
    receipts = STAGES[: stop + 1]
    data = {k: p.read(k) for k in receipts}
    need(token == p.old.pin(last), "wrong previous receipt")
    method = data[p.MASK]["method"]
    spec = p.require(p.PLAN, method)
    need(p.fixed(p.sources()) == spec["code"])
    need(data[p.MASK]["counts"] == p.COUNT)
    for i, path in enumerate(receipts[1:], 1):
        item = data[path]
        prev = "commitments" if path == p.REVIEW else "prior"
        need(item[prev] == p.old.pin(receipts[i - 1]) and item["method"] == method)
    if p.REVIEW in data:
        need(data[p.REVIEW]["rebuilt_feature_values"] == 589824)
        need(data[p.REVIEW]["unique_commitments"] == 4096)
        need(data[p.REVIEW]["rebuilt_queries"] == p.COUNT)
    if p.OBS in data:
        need(data[p.OBS]["numeric"] == p.old.pin(p.PACKET))
        need(data[p.OBS]["held_visible"] == 0)
    if p.COLD in data:
        need(data[p.COLD]["files"] == data[p.ACTIONS]["files"])
    return method, data


def verify_receipts(data, state):
    if state in (p.CHECKED, p.RELEASE, p.FINAL):
        hashes = {name: p.old.pin(p.HOME / name) for name in ACTIONS}
        need(hashes == data[p.ACTIONS]["files"] == data[p.COLD]["files"])
        if p.CHECKED in data:
            need(data[p.CHECKED]["files"] == hashes and data[p.CHECKED]["blocks"] == 8)
    if state in (p.RELEASE, p.FINAL):
        need(data[p.OBS]["visible"] == p.fixed(p.shards("visible")))
        if p.RELEASE in data:
            need(data[p.RELEASE]["terminal"] == p.fixed(p.shards("terminal")))


def inputs_for(stage):
    need(stage in STAGES[2:])
    files = [p.PLAN, *STAGES[: STAGES.index(stage)], policy.DRAFTS]
    if stage != p.OBS:
        files.append(p.PACKET)
    if stage in (p.CHECKED, p.RELEASE, p.FINAL):
        files.extend(p.POLICY)
    if stage in (p.OBS, p.RELEASE, p.FINAL):
        files.extend(p.fixed_input())
    if stage in (p.RELEASE, p.FINAL):
        files.extend(p.shards("visible"))
    if stage == p.FINAL:
        files.extend(p.shards("terminal"))
    return sorted(set(files))


def guard_test(paths):
    """Test denial before reading the first byte. Also check absent paths."""
    for path in paths:
        try:
            stream = path.open("rb")
        except PermissionError:
            continue
        except FileNotFoundError as exc:
            raise ValueError("study path was not blocked") from exc
        else:
            stream.close()
            raise ValueError("unexpected permission")


def observations(key):
    allowed = inputs_for(p.OBS) + [sample.ENVELOPES["visible"]]
    outputs = [p.OBS, p.PACKET, *p.shards("visible")]
    p.assert_clear([*outputs, *p.POLICY, *p.shards("terminal"), *STAGES[3:]])
    p.prevent(allowed, outputs)
    guard_test([sample.KEYS, sample.ENVELOPES["terminal"], *p.shards("terminal")])
    method, data = chain(p.REVIEW, key)
    p.authenticate(method)
    mask = data[p.MASK]
    observed = sample.external(method, mask, "visible", create=True)
    packet = rank.packet(method, observed, rank.coefficients())
    need(p.old.pin(p.REVIEW) == key)
    numeric = p.write(p.PACKET, packet)
    need(len(packet["observations"]) == 256)
    return p.write(
        p.OBS,
        {
            "method": method,
            "prior": key,
            "visible": p.fixed(p.shards("visible")),
            "held_visible": 0,
            "rows": len(observed),
            "numeric": numeric,
        },
    )


def decisions(stage, key, audit_only=False):
    """One isolation boundary per decision run, including post-release replication."""
    need(stage in (p.ACTIONS, p.COLD, p.CHECKED))
    need(not audit_only or stage in (p.COLD, p.CHECKED))
    prior = STAGES[STAGES.index(stage) - 1]
    outputs = [stage, *(p.POLICY if stage == p.ACTIONS else [])]
    if audit_only:
        outputs = []
    else:
        p.assert_clear([*outputs, *STAGES[STAGES.index(stage) + 1 :], *p.shards("terminal")])
    p.prevent(inputs_for(stage), outputs)
    guards = [
        sample.KEYS,
        *sample.ENVELOPES.values(),
        *p.shards("visible"),
        *p.shards("terminal"),
        p.allocation.PANEL,
        p.old.ORIGIN / "capacity.json",
    ]
    if stage == p.COLD:
        guards.extend(p.POLICY)
    guard_test([*guards, *p.OUTPUT, *STAGES[STAGES.index(stage) + 1 :]])
    method, data = chain(prior, key)
    packet = p.read(p.PACKET)
    authors, source = policy.load()
    if stage == p.CHECKED:
        verify_receipts(data, stage)
        policy.independent(packet, source, policy.read_choice, method)
        verify_receipts(data, stage)
        files = data[p.ACTIONS]["files"]
    else:
        files = policy.primary(packet, authors, method, persist=stage == p.ACTIONS)
        if stage == p.COLD:
            need(files == data[p.ACTIONS]["files"], "blind replay disagreement")
    need(set(files) == set(ACTIONS))
    need(chain(prior, key) == (method, data))
    if audit_only:
        return key
    return p.write(
        stage, {"prior": key, "method": method, "blocks": 8, "files": files, "no_terminal": True, "run": stage.stem}
    )


def terminal(key):
    outputs = [p.RELEASE, *p.shards("terminal")]
    p.assert_clear([*outputs, *p.OUTPUT, p.FINAL])
    p.prevent(inputs_for(p.RELEASE) + [sample.ENVELOPES["terminal"]], outputs)
    guard_test([sample.KEYS, sample.ENVELOPES["visible"]])
    method, data = chain(p.CHECKED, key)
    p.authenticate(method)
    verify_receipts(data, p.RELEASE)
    occupied = set(), set()
    sample.external(method, data[p.MASK], "visible", used=occupied)
    need(p.old.pin(p.CHECKED) == key)
    rows = sample.external(method, data[p.MASK], "terminal", used=occupied, create=True)
    need(len(occupied[0]) == len(occupied[1]) == 4096 and len(rows) == 928)
    verify_receipts(data, p.RELEASE)
    return p.write(
        p.RELEASE, {"method": method, "prior": key, "rows": len(rows), "terminal": p.fixed(p.shards("terminal"))}
    )


def score(key, replay):
    writes = [*p.OUTPUT, p.FINAL]
    sources = inputs_for(p.FINAL)
    if replay:
        sources.extend(writes)
        writes = []
    p.assert_clear(writes)
    p.prevent(sources, writes)
    guard_test([sample.KEYS, *sample.ENVELOPES.values()])
    if replay:
        previous = p.require(p.FINAL, key)
        key = previous["prior"]
    method, data = chain(p.RELEASE, key)
    p.authenticate(method)
    verify_receipts(data, p.FINAL)
    occupied = set(), set()
    rows = sample.external(method, data[p.MASK], "visible", used=occupied)
    beta = rank.coefficients()
    numeric = rank.packet(method, rows, beta)
    need(digest(pack(numeric)) == data[p.OBS]["numeric"])
    terminal_rows = sample.external(method, data[p.MASK], "terminal", used=occupied)
    need(len(occupied[0]) == len(occupied[1]) == 4096)
    truth = rank.truth(terminal_rows, beta)
    strata = p.read(p.allocation.PANEL)["strata"]
    authors, _ = policy.load()
    tally = {}
    for name, values in pricing.evaluate(authors, truth, policy.read_choice, strata):
        need(name in RESULTS and name not in tally)
        tally[name] = p.write(p.HOME / name, values, replay)
    need(set(tally) == set(RESULTS))
    need(chain(p.RELEASE, key) == (method, data))
    verify_receipts(data, p.FINAL)
    stats = p.read(p.HOME / "estimates.json")
    summary = {
        "method": method,
        "prior": key,
        "files": tally,
        "blocks": 8,
        "components": 232,
        "comparisons": 53,
        "contrasts_rebuilt": 8 * 232 * 53,
        "draws": 50000,
        "directional": sum(v["passes"] for v in stats["effects"].values()),
        "joint": stats["decision"]["base"]["sustained"],
    }
    return p.write(p.FINAL, summary, replay)


def public_check(token):
    """Check the frozen public lineage using hashes, with no private projections required."""
    p.prevent(inputs_for(p.FINAL) + [*p.OUTPUT, p.FINAL], [])
    guard_test([sample.KEYS, *sample.ENVELOPES.values()])
    method, rows = chain(p.FINAL, token)
    p.authenticate(method)
    verify_receipts(rows, p.FINAL)
    need(rows[p.FINAL]["files"] == {k: p.old.pin(p.HOME / k) for k in RESULTS})
    occupied = set(), set()
    for phase in p.PHASES:
        sample.external(method, rows[p.MASK], phase, used=occupied)
    need(len(occupied[0]) == len(occupied[1]) == 4096)
    return token


def run(args):
    if args == ["--plan"]:
        return p.plan()
    need(len(args) == 2 and p.inputs.blind.f.hexadecimal(args[1]))
    op, key = args
    actions = {
        "--generate": sample.generate,
        "--rebuild": review.check,
        "--support": observations,
        "--choose": lambda k: decisions(p.ACTIONS, k),
        "--cold": lambda k: decisions(p.COLD, k),
        "--verify": lambda k: decisions(p.CHECKED, k),
        "--terminal": terminal,
        "--score": lambda k: score(k, False),
        "--repeat": lambda k: score(k, True),
        "--check": public_check,
        "--replay-actions": lambda k: decisions(p.COLD, k, audit_only=True),
        "--replay-reference": lambda k: decisions(p.CHECKED, k, audit_only=True),
    }
    need(op in actions)
    return actions[op](key)


if __name__ == "__main__":
    print("external", sys.argv[1], run(sys.argv[1:]), flush=True)
