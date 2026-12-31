"""A single dispatch boundary for the reviewed, closed first batch. See INTERRUPTION.md."""
from collections import Counter
import json
import sys
from types import SimpleNamespace

import history_book as h
import issue_turns as driver
from decision_trace import need
from index_inputs import HERE, pack, read, sha, store

ORIGINAL = "fb7cbbc2c823bc6cb8ac689297cdf68880e627b7560ec4c9f5f6f8def4dfabb0"
BINARY = "fec77e622ad6f7f56da64dfc0cfc52adc0b5e2d86fe05c70460c2ec1c3d2c330"
FIRST = "218f00ba7c9d6c6b6a4043e3947ef5b5fec98052d8cd59d9f516c4a495c04aa8"
PROJECTIONS = "ac18dbfc51d5653f7e8870a3e4199b93e5ce8b76b9313d20051b86bd5f76ef78"
LOCK = HERE / "first_batch.lock"
AMENDMENT = tuple(HERE / p for p in ("batch_review.py", "test_batch_review.py", "INTERRUPTION.md"))
ITEMS = frozenset(("todo_list", "plan", "error", "warning", "tool_call", "dynamic_tool_call",
                   "command_execution", "file_change", "mcp_tool_call", "web_search",
                   "collab_tool_call", "image_view", "context_compaction"))


def category(line):
    """Only allow an enumerated item type and a start/finish flag. No raw data."""
    try:
        row = json.loads(line)
        if isinstance(row, dict):
            phase = row.get("type")
            item = row.get("item")
            if phase in ("item.started", "item.completed") and type(item) is dict:
                label = item.get("type")
                return phase, label if type(label) is str and label in ITEMS else "unclassified"
    except (ValueError, RecursionError):
        pass
    return "unknown", "unclassified"


def instrument(meter, gate, emit):
    """No change to the client or to the set of accepted items."""
    class Description(meter.MeteredTurn):
        def __init__(self):
            super().__init__()
            self.trial_case = gate.context.job

        def observe(self, line, elapsed):
            previous = len(self.events)
            super().observe(line, elapsed)
            if (len(self.events) > previous and self.events[-1][0] == "unexpected_item"):
                need("unexpected_tool" in self.problems)
                emit(self.trial_case, self.events[-1][1], *category(line))

    return SimpleNamespace(delivery=meter.delivery, verify=meter.verify, MeteredTurn=Description)


def reviewed(state, rows, events):
    need(state.index == 1 and len(events) == 2 and len(rows) == 3)
    first = [j.key for j in state.jobs[0]]
    need(first == ["index25-00-shared-1", "index25-01-shared-1", "index25-02-shared-1"])
    need(events[1]["started"] == first and [r["case"] for r in rows] == first)
    need([r["status"] for r in rows] == ["failed_delivery", "valid", "valid"])
    need(rows[0]["issues"] == ["unexpected_tool"] and rows[0]["rule"] is None)
    need(all(r["exit_code"] == 0 and r["pending"] is None and r["interruption"] is None for r in rows))
    need(h.cutoff(rows[:1]) and not h.cutoff(rows[1:]))
    need([r["usage"]["total_tokens"] for r in rows] == [38641, 22737, 21349])
    need(all(state.actions[0, a] == [None] for a in h.w.ARMS))
    need(all(len(state.actions[b, a]) == 1 and state.actions[b, a][0].export() == rows[b]["rule"]
             for b in (1, 2) for a in h.w.ARMS))
    need(all(not state.actions[b, a] for b in range(3, 12) for a in h.w.ARMS))
    need(set(state.audit) == set(first))
    unassigned = [job.key for batch in state.jobs[1:] for job in batch]
    need(len(unassigned) == len(set(unassigned) - set(first)) == 153)
    need([j.key for j, _ in state.next()] == unassigned[:3])
    need(sha(pack(rows)) == PROJECTIONS)
    need(sha(b"".join(map(pack, events))) == FIRST)
    return first, unassigned


def report(state, rows, events, amendments):
    first, unassigned = reviewed(state, rows, events)
    return dict(plan=ORIGINAL, binary=BINARY, ledger=FIRST, three_projections=PROJECTIONS,
                paused_slots=first, excluded_offer=first[0], dispositions=Counter(r["status"] for r in rows),
                budget=h.total(rows), next_batch=unassigned[:3], remaining=len(unassigned),
                files=h.client.a.fixed(amendments), unassigned_sha256=sha(pack(unassigned)))


def certification(root):
    raw = h.read(root / "index25-00-shared-1.json",
                 "b96e8dd5e183fb41a6bfdfb9a42a69d91b29d1c0e510a770c3bea0d7b50b17d3")
    row = json.loads(raw)
    need(row["raw"] is None and row["problems"] == ["unexpected_tool"])
    need([e for e in row["events"] if e[0] == "unexpected_item"] == [["unexpected_item", 99.785745]])
    need(row["events"][-1][0] == "turn.completed")


def run(args):
    need(len(args) == 2 and args[0] in ("--document", "--verify", "--next"))
    mode, key = args
    need(h.client.a.hexadecimal(key))
    driver.earlier()
    h.client.a.clear(tuple(HERE / name for name in ("routes.lock", "review.lock", "target.lock", "results.lock")))
    before = mode == "--document"
    if before:
        need(key == ORIGINAL)
        h.client.a.clear((LOCK,))
    files = h.authorized()
    inputs = [*files, *(h.home() / k for k in h.FILES), h.PROBE, h.PLAN, *AMENDMENT]
    meter = h.client.runtime()
    gate = None if before else h.Gate(meter)
    if not before:
        inputs.append(LOCK)
    h.protect(inputs, (LOCK,) if before else (), receipts=True, dispatch=gate.process if gate else None)
    state = h.locked(ORIGINAL, files)
    binding = h.client.a.read(h.PROBE)
    need(binding["executable"] == BINARY)
    root = h.location()
    need((root / "run.lock").is_file())
    with h.exclusive(root / "run.lock"):
        source = root / h.EVENTS
        read(source, FIRST)
        certification(root)
        rows = driver.verify(meter, state, ORIGINAL, BINARY)
        value = pack(report(state, rows, h.lines(source), AMENDMENT))
        if not before:
            need(read(LOCK, key) == value)
            need(gate.probe() == binding and gate.turns == 0)
        else:
            store(LOCK, value, True)
        need(read(source, FIRST))
        print("first batch verified", "3 charged", "153 unassigned", sha(value), flush=True)
        if mode != "--next":
            return
        gate.started.update(r["case"] for r in rows)
        need(len(gate.started) == 3 and not gate.allowed)
        watched = instrument(meter, gate, lambda *x: print("rejected item", *x, flush=True))
        driver.conduct(watched, gate, state, ORIGINAL, BINARY)
        need(state.index == 52 and gate.turns <= 153 and len(gate.started) <= 156)


if __name__ == "__main__":
    run(sys.argv[1:])
