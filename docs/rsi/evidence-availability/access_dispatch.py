"""Deliver a single prevalidated numerical packet using the pinned restricted local client."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import sys

from availability import HERE, PREVIOUS, document, home, need, pack, put, read, sha
import access_schema as schema
import access_contract as contract
import access_charges as audit

sys.path.insert(0, str(PREVIOUS))
import issue_edits as api

need(Path(api.__file__).resolve() == PREVIOUS/"issue_edits.py" and api.design is contract.prior)
need(api.verify_usage is audit.audit)
h, limited, client = api.h, api.limited, api.client


class Round(api.Round):
    """Require the ordered cases, text digests and exact history for every slot."""
    def __init__(self, g, plan, messages, opening, sizes, earlier):
        need(plan["generation"] == g and plan["messages"] == sha(pack(messages)))
        roster = schema.groups(g)
        need([[k for k, _ in row] for row in plan["order"]] == roster)
        need(set(messages) == set(plan["details"]) == {k for trio in roster for k in trio})
        need(plan["shortest"] == min(map(len, messages.values())))
        need(plan["longest"] == max(map(len, messages.values())))
        need(plan["different"] == len(set(messages.values())))
        need(g != 1 or plan["different"] == 1)
        past = schema.histories(earlier, g)
        self.jobs = []
        self.index = 0
        for trio in plan["order"]:
            group = []
            for key, digest in trio:
                text = messages[key]
                need(sha(text.encode()) == digest)
                fit = schema.validate(text, opening, plan["details"][key], g, key.split("-")[2], sizes, past[key])
                need(fit == plan["calibration"])
                group.append((api.Slot(key), text))
            self.jobs.append(tuple(group))
        need(len(self.jobs) == (4 if g == 1 else 12))

    def next(self):
        need(0 <= self.index < len(self.jobs))
        return self.jobs[self.index]


class Gate(api.Gate):
    """Admit the inherited command on this generation's smaller, ordered roster."""
    def __init__(self, meter, g, directory):
        limited.RestrictedGate.__init__(self, meter)
        self.directory = directory
        self.groups = schema.groups(g)
        self.counter = 0

    def start_batch(self, cases):
        need(0 <= self.counter < len(self.groups) and self.turns == 3*self.counter)
        super().start_batch(cases)


def complete(rows):
    need(not h.cutoff(rows) and all(r["status"] in ("valid", "invalid_expression") and
         r["usage"]["total_tokens"] is not None for r in rows), "delivery stopped, preserve reservation")


def deliver(state, key, meter, gate, binary):
    directory = gate.directory
    ledger = directory/h.EVENTS
    need(state.index == gate.turns == 0 and not ledger.exists())
    hashes = {job.key: sha(msg.encode()) for cases in state.jobs for job, msg in cases}
    need(len(hashes) == 3*len(gate.groups) == 3*len(state.jobs))
    wrapped = limited.monitor(meter, lambda *x: print("rejected item", *x, flush=True))
    wrapped.delivery = api.Delivery(meter.delivery, directory, hashes)
    wrapped.delivery._Turn = client.observed_type(wrapped)
    with ThreadPoolExecutor(max_workers=3) as pool:
        while state.index < len(state.jobs):
            batch = state.next()
            targets = [job.key for job, _ in batch]
            for job, _ in batch:
                path = directory/(job.key+".json")
                client.a.clear((path, path.with_suffix(".pending")))
            need(client.binary(Path(gate.exe)) == binary and not gate.allowed)
            start = h.reservation(state, key, binary)
            h.append(ledger, start)
            gate.start_batch(targets)
            print("reserved", state.index+1, *targets, flush=True)
            requests = [pool.submit(gate.issue, wrapped, item) for item in batch]
            for future in requests:
                future.result()
            gate.allowed.clear()
            rows = [api.recover(wrapped, directory, item) for item in batch]
            end = h.final(start, rows, client.binary(Path(gate.exe)), gate.started.intersection(targets))
            h.reconcile(state, start, end, rows, key, binary)
            h.append(ledger, end)
            for row in rows:
                print(row["case"], row["status"], "tokens", row["usage"]["total_tokens"],
                      "reconnects", row["reconnects"], "issues", row["issues"], flush=True)
            complete(rows)
    need(gate.turns == len(gate.started) == len(hashes) and gate.counter == len(state.jobs))
    print("closed", state.index, sha(read(ledger)), flush=True)


def collect(g, state, key, meter, directory, settings):
    events = h.lines(directory/h.EVENTS)
    groups = schema.groups(g)
    need(len(events) == len(groups)*2 and state.index == 0)
    rows = []
    expected = {directory/"run.lock", directory/h.EVENTS}
    for index, names in enumerate(groups):
        start, end = events[index*2:index*2+2]
        batch = [api.recover(meter, directory, item) for item in state.next()]
        need(end["started"] == sorted(names))
        h.reconcile(state, start, end, batch, key, settings["executable"])
        complete(batch)
        for result in batch:
            api.verify_usage.assignment(result, settings)
            expected.add(directory/(result["case"]+".json"))
        rows.extend(batch)
    need(expected == set(directory.iterdir()) and state.index == len(groups))
    need(len({v["receipt"] for v in rows}) == len(rows))
    arms = ("shared",) if g == 1 else schema.CONDITIONS
    parts = {a: h.total([r for r in rows if r["case"].split("-")[2] == a]) for a in arms}
    need(all(z["n"] == 12 for z in parts.values()))
    payload = pack(dict(generation=g, responses=rows, events=events, charges=dict(all=h.total(rows), arm=parts)))
    return payload, pack(dict(plan=key, generation=g, records=sha(payload), arguments=limited.STAMP,
                              ledger=sha(read(directory/h.EVENTS))))


def restrict(directory, inputs, outputs, gate):
    area = home()
    need(directory.parent == area and directory.name in {f"coverage_g{g}" for g in schema.ROUNDS})
    hook = h.boundary(inputs, outputs, directory, gate.process if gate else None, root=area)
    sys.addaudithook(hook)
    forbidden = ("panels.json", "teaching.json", "assessment.json", "outcomes.json", "support.json",
                 "set-000-01.bin", "unlisted.synthetic")
    for p in [*(area/k for k in forbidden), HERE/"inventory.json", h.HERE/"slots.jsonl"]:
        try:
            hook("open", (str(p), "r", os.O_RDONLY))
        except PermissionError:
            continue
        raise RuntimeError("unlisted data accessible")
    try:
        with (area/"unlisted.synthetic").open("rb"):
            raise RuntimeError("unlisted file")
    except PermissionError:
        return


def run(args):
    need(len(args) == 3 and args[0] in ("--ready", "--dispatch", "--record", "--check"))
    need(len(args[1]) == 1 and args[1] in "12345" and client.a.hexadecimal(args[2]))
    mode, g, key = args[0], int(args[1]), args[2]
    packet, output, proof, verification = contract.files(g)
    plan = document(packet, key)
    sig = plan["signature"]
    protocol = contract.locked(sig)
    inputs = protocol["inputs"]
    need(plan["generation"] == g and inputs["restricted"] == limited.STAMP)
    need(protocol["order"][g-1] == schema.groups(g))
    earlier, _ = audit.earlier(g, sig, plan["previous"], protocol)
    settings = document(h.PROBE, inputs["runtime"])
    h.previous.setup(settings)
    need(settings["executable"] == limited.first.BINARY)
    new = mode in ("--ready", "--dispatch")
    dest = client.a.plain(contract.root(g))
    file, opening = contract.packet(g), HERE/"writer.md"
    allowed = [file, opening, h.PROBE, *client.DEPS]
    if new:
        client.a.clear((dest, output, proof, verification, HERE/"assessment.lock"))
        if g < 5:
            contract.clear(g+1)
    elif mode == "--record":
        client.a.clear((output, proof, verification))
    else:
        allowed.extend((output, proof))
    meter = client.runtime()
    gate = Gate(meter, g, dest) if new else None
    restrict(dest, allowed, (output, proof) if mode == "--record" else (), gate)
    written = read(opening, inputs["files"]["writer.md"]).decode("ascii")
    state = Round(g, plan, document(file, plan["messages"]), written, protocol["groups"], earlier)
    if new:
        need(client.binary(Path(gate.exe)) == settings["executable"])
        version = gate.probe()
        need(version == dict(settings, arguments=list(limited.COMMAND)) and gate.turns == 0)
        print("checked", g, len(state.jobs)*3, "unissued assignments", limited.STAMP, flush=True)
        if mode == "--ready":
            return
        dest.mkdir(mode=0o700)
    need(dest.is_dir() and dest.resolve() == dest)
    if not new:
        need((dest/"run.lock").is_file())
    with h.exclusive(dest/"run.lock"):
        if new:
            deliver(state, key, meter, gate, settings["executable"])
        else:
            payload, record = collect(g, state, key, meter, dest, settings)
            put(output, payload, mode == "--record")
            print("closed", g, put(proof, record, mode == "--record"))


if __name__ == "__main__":
    run(sys.argv[1:])
