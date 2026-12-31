"""One sealed edit round on the restricted local client. No corpus or scoring input."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
import os
from pathlib import Path
import sys
import time

from archive_client import HERE, document, home, need, pack, put, read, sha
import edit_design as design

# Keep the client process separate from the evidence generators.
sys.path.insert(0, str(design.PREV))
import history_book as h
import restricted_delivery as limited
import client_review
import verify_usage

client = h.client
need(h.HERE == design.PREV and h.client.MODEL == design.MODEL and h.client.EFFORT == design.EFFORT)
need(h.w.p.FIELDS == client.p.FIELDS and client.book.TIMEOUT == 1200)
need(client.book.INPUT_CAP == 24000 and client.book.OUTPUT_CAP == 8000)


def numeric(value):
    if type(value) is list:
        for child in value:
            numeric(child)
        return
    need(value is None or type(value) is int and -1000 <= value <= 2400)


def validate_text(message, opening, record, edit):
    need(type(message) is str and message.isascii() and 0 < len(message) <= 24000)
    need(message.startswith(opening + "\n"))
    raw = message[len(opening) + 1:].encode()
    obj = json.loads(raw)
    need(pack(obj) == raw and set(obj) == {"edit", "original", "current", "offers", "priors", "fixed", "examples"})
    need(obj["original"] == h.w.p.INITIAL.export() and obj["edit"] == edit)
    need(h.w.p.Rule.parse(obj["current"]).export() == obj["current"])
    need(edit == 2 or obj["original"] == obj["current"])
    need(set(obj["fixed"]) == {"counts", "mean", "single", "reference"})
    need(len(obj["priors"]) == len(obj["examples"]) == 6 and len(obj["offers"]) == 5)
    for entry in (*obj["fixed"].values(), obj["priors"], obj["examples"]):
        numeric(entry)
    for pos, formula in enumerate(obj["offers"], 1):
        need((formula is None) == (obj["priors"][pos] is None))
        if formula is not None:
            need(h.w.p.Polynomial.parse("rank", formula).encode() == formula)
    need(len(record["locations"]) == 6 and record["shown"] == sha(pack(obj["examples"])))
    need(len({x[0] for x in record["locations"]}) == 6 and record["locations"] == sorted(record["locations"]))
    for (pair, turn, action), (chosen, delta, view) in zip(record["locations"], obj["examples"], strict=True):
        need(0 <= pair < 384 and 1 <= turn <= 5 and action in (1, 2))
        need(chosen in (0, 1, 2) and type(delta) is int and -2 <= delta <= 2)
        need(len(view) == len(h.w.p.CREDIT) and all(type(x) is int and abs(x) <= 1000 for x in view))
        data = dict(zip(h.w.p.CREDIT, view, strict=True))
        need(data["r"] == (action - 1) * 1000 and data["w"] == 1000 * int(action == chosen))
    return sha(pack({k: v for k, v in obj.items() if k != "examples"}))


@dataclass(frozen=True, slots=True)
class Slot:
    key: str


class Round:
    def __init__(self, phase, manifest, texts, opening):
        need(manifest["phase"] == phase and manifest["messages"] == sha(pack(texts)))
        expected = design.schedule(phase)
        need([[k for k, _ in g] for g in manifest["order"]] == expected)
        need(set(texts) == set(manifest["evidence"]) == {v for group in expected for v in group})
        self.jobs = []
        self.index = 0
        shared = {}
        for group in manifest["order"]:
            jobs = []
            for k, digest in group:
                msg = texts[k]
                need(sha(msg.encode()) == digest)
                token = validate_text(msg, opening, manifest["evidence"][k], design.STAGES.index(phase) + 1)
                if phase == "one":
                    need(shared.setdefault(k.split("-")[1], token) == token)
                jobs.append((Slot(k), msg))
            self.jobs.append(tuple(jobs))
        need(len(self.jobs) == 36 and (phase != "one" or len(shared) == 12))

    def next(self):
        need(0 <= self.index < 36)
        return self.jobs[self.index]

    def accept(self, rows):
        for (job, text), row in zip(self.next(), rows, strict=True):
            need(row["case"] == job.key and row["request"] == sha(text.encode()))
            need((row["rule"] is not None) == (row["status"] == "valid"))
            if row["rule"] is not None:
                need(h.w.p.Rule.parse(row["rule"]).export() == row["rule"])
        self.index += 1


class Gate(limited.RestrictedGate):
    """The same restricted command, bound to one independently ordered set of 108."""
    def __init__(self, meter, phase, directory):
        super().__init__(meter)
        self.directory = directory
        self.groups = design.schedule(phase)
        self.counter = 0

    def start_batch(self, cases):
        need(self.counter < 36 and cases == self.groups[self.counter])
        super().start_batch(cases)
        self.counter += 1

    def process(self, exe, args, cwd, env):
        if client.exact(args, [self.exe, "--version"]):
            return super().process(exe, args, cwd, env)
        admit = client.admit
        admit(exe == self.exe or (sys.platform == "win32" and exe is None))
        admit(env == self.env and cwd and Path(cwd).resolve().parent == self.tmp)
        admit(limited.allowed(self.exe, args) and getattr(self.context, "checked", None) == cwd)
        job = getattr(self.context, "job", None)
        with self.lock:
            admit(job in self.allowed and job not in self.started and self.counter > 0)
            admit(self.allowed == set(self.groups[self.counter - 1]))
            admit(self.turns == len(self.started) and self.turns < 108)
            file = client.a.plain(Path(cwd) / "schema.json")
            schema = json.loads(file.read_bytes())
            fields = h.w.p.FIELDS
            admit(schema == dict(type="object", required=list(fields), additionalProperties=False,
                                 properties={k: {"type": "string"} for k in fields}))
            self.started.add(job)
            self.turns += 1
            self.context.checked = None

    def issue(self, meter, item):
        job, message = item
        need(job.key in self.allowed and self.directory == meter.delivery.store)
        path = client.a.plain(self.directory / (job.key + ".json"))
        client.a.clear((path, path.with_suffix(".pending")))
        self.context.job = job.key
        try:
            meter.delivery.invoke(path, job.key, message, h.w.p.FIELDS, timeout=1200)
        finally:
            self.context.job = None


class Delivery(limited.RestrictedDelivery):
    """The inherited process and stream parser with this round's receipt path."""
    def __init__(self, reader, directory, hashes):
        super().__init__(reader)
        self.store = directory
        self.hashes = hashes

    def invoke(self, path, name, prompt, fields, *, timeout):
        d = self.reader
        need(self._Turn is not None and fields == h.w.p.FIELDS and timeout == 1200)
        need(name in self.hashes and self.hashes[name] == sha(prompt.encode()))
        need(path == self.store / (name + ".json") and prompt.isascii() and 0 < len(prompt) <= 24000)
        pending = path.with_suffix(".pending")
        h.client.a.clear((path, pending))
        start = time.monotonic()
        row = dict(id=name, prompt=prompt, prompt_sha256=h.sha(prompt.encode()), started=d._utc(),
                   requested=d.MODEL, effort=d.EFFORT, timeout_limit=timeout, actual_model=None,
                   cost_usd=None, raw=None, error=None, events=[], problems=[], reconnections=0,
                   https_retry=False, model_unavailable=False, turn_completed_seconds=None,
                   completed_by_360s=False, client_arguments=limited.STAMP, **dict.fromkeys(d.COUNTERS))
        d._save(pending, row)
        h.client.a.clear((path,))
        try:
            executable = os.environ["CODEX_APP_RUNTIME_CLI_PATH"]
            need(all(os.getenv(label, "local").strip().lower() == "local"
                     for label in ("WEBUI_V2_MODE", "VENUSFACTORY_RUNTIME_MODE")))
            need(Path(executable).is_absolute() and Path(executable).is_file())
            self.execute(row, executable, prompt, fields, timeout)
        except Exception as exc:
            row.update(error="transport_exception", problems=["transport_exception"],
                       exception_type=type(exc).__name__)
        row.update(finished=d._utc(), seconds=round(time.monotonic() - start, 6))
        d._save(path, row)
        pending.unlink()
        return row

def recover(meter, directory, item):
    job, message = item
    path = client.a.plain(directory / (job.key + ".json"))
    need(not path.with_suffix(".pending").exists())
    raw = read(path)
    record = json.loads(raw, object_pairs_hook=meter.delivery._unique)
    client_review.check_events(record, True)
    parsed = client.project(meter, record, job, message, sha(raw))
    return dict(parsed, exit_code=record.get("exit"), pending=None, interruption=None)


def conduct(state, key, meter, gate, binary):
    directory = gate.directory
    ledger = directory / h.EVENTS
    need(state.index == gate.turns == 0 and not ledger.exists())
    hashes = {job.key: sha(msg.encode()) for cases in state.jobs for job, msg in cases}
    need(len(hashes) == 108)
    wrapped = limited.monitor(meter, lambda *x: print("rejected item", *x, flush=True))
    wrapped.delivery = Delivery(meter.delivery, directory, hashes)
    wrapped.delivery._Turn = client.observed_type(wrapped)
    while state.index < 36:
        batch = state.next()
        targets = [job.key for job, _ in batch]
        for job, _ in batch:
            path = directory / (job.key + ".json")
            client.a.clear((path, path.with_suffix(".pending")))
        need(client.binary(Path(gate.exe)) == binary and not gate.allowed)
        start = h.reservation(state, key, binary)
        h.append(ledger, start)
        gate.start_batch(targets)
        print("reserved", state.index + 1, *targets, flush=True)
        with ThreadPoolExecutor(max_workers=3) as pool:
            requests = [pool.submit(gate.issue, wrapped, item) for item in batch]
            for future in requests:
                future.result()
        gate.allowed.clear()
        rows = [recover(wrapped, directory, item) for item in batch]
        end = h.final(start, rows, client.binary(Path(gate.exe)), gate.started.intersection(targets))
        h.reconcile(state, start, end, rows, key, binary)
        h.append(ledger, end)
        for row in rows:
            print(row["case"], row["status"], "tokens", row["usage"]["total_tokens"],
                  "reconnects", row["reconnects"], "issues", row["issues"], flush=True)
        need(not h.cutoff(rows) and all(r["status"] != "failed_delivery" for r in rows),
             "delivery stopped, preserve completed and reserved cases")
    need(gate.turns == len(gate.started) == 108 and gate.counter == 36)
    print("closed", state.index, sha(read(ledger)), flush=True)


def account(phase, rows):
    expected = [v for batch in design.schedule(phase) for v in batch]
    need([r["case"] for r in rows] == expected and len({r["receipt"] for r in rows}) == len(rows) == 108)
    by = {a: h.total([r for r in rows if r["case"].split("-")[2] == a]) for a in design.ARMS}
    need(all(v["n"] == 12 for v in by.values()))
    return dict(phase=phase, aggregate=h.total(rows), arms=by)


def collect(phase, state, key, meter, directory, settings):
    events = h.lines(directory / h.EVENTS)
    need(len(events) == 72 and state.index == 0)
    rows = []
    expected = {directory / "run.lock", directory / h.EVENTS}
    for index in range(36):
        start, end = events[index * 2:index * 2 + 2]
        jobs = state.next()
        batch = [recover(meter, directory, item) for item in jobs]
        need(end["started"] == sorted(job.key for job, _ in jobs))
        h.reconcile(state, start, end, batch, key, settings["executable"])
        for result in batch:
            verify_usage.assignment(result, settings)
            expected.add(directory / (result["case"] + ".json"))
        need(not h.cutoff(batch) and not any(v["status"] == "failed_delivery" for v in batch))
        rows.extend(batch)
    need(expected == set(directory.iterdir()) and state.index == 36)
    data = pack(dict(phase=phase, responses=rows, events=events, accounting=account(phase, rows)))
    return data, pack(dict(plan=key, phase=phase, records=sha(data), arguments=limited.STAMP,
                           ledger=sha(read(directory / h.EVENTS))))


def contract(phase, key):
    plan = document(HERE / ("messages_" + phase + ".lock"), key)
    policy = design.approved(plan["signed"])
    need(policy["restricted"] == limited.STAMP)
    need(plan["phase"] == phase and (phase == "one") == (plan["earlier"] is None))
    if phase == "two":
        checked = document(HERE / "verified_one.lock", plan["earlier"])
        one = document(HERE / "closed_one.lock", checked["closed"])
        need(checked["phase"] == one["phase"] == "one" and checked["verified"] == 108)
        need(one["records"] == checked["records"] and one["arguments"] == limited.STAMP)
        need(document(HERE / "messages_one.lock", one["plan"])["signed"] == plan["signed"])
        read(HERE / "charged_one.json", checked["records"])
    settings = document(h.PROBE, policy["runtime"])
    h.previous.setup(settings)
    need(settings["executable"] == limited.first.BINARY and len(policy["order"][phase]) == 36)
    return plan, settings


def protect(directory, inputs, outputs, gate=None):
    area = home()
    need(directory.parent == area and directory.name in ("authors_one", "authors_two"))
    audit = h.boundary(inputs, outputs, directory, None if gate is None else gate.process, root=area)
    sys.addaudithook(audit)
    prohibited = ("allocation.json", "prior_keys.json", "examples.json", "calendar.json",
                  "vectors_support.json", "vectors_target.json", "vectors_teaching.json",
                  "support_labels.json", "target_labels.json", "sets/first.bin")
    for path in [*(area / name for name in prohibited), HERE / "unlisted.synthetic", h.HERE / "slots.jsonl"]:
        try:
            audit("open", (str(path), "r", os.O_RDONLY))
        except PermissionError:
            continue
        raise RuntimeError("unavailable material in author process")
    try:
        with (area / "unlisted.synthetic").open("rb"):
            raise RuntimeError("unexpected file access")
    except PermissionError:
        return


def run(args):
    need(len(args) == 3 and args[0] in ("--ready", "--dispatch", "--record", "--check"))
    mode, phase, key = args
    need(phase in design.STAGES and client.a.hexadecimal(key))
    plan, settings = contract(phase, key)
    new = mode in ("--ready", "--dispatch")
    dest = client.a.plain(home() / ("authors_" + phase))
    outputs = [HERE / (part + phase + suffix) for part, suffix in
               (("charged_", ".json"), ("closed_", ".lock"))]
    file = home() / ("messages_" + phase + ".json")
    opening = HERE / "writer.md"
    inputs = [file, opening, h.PROBE, *client.DEPS]
    if new:
        client.a.clear((dest, *outputs, HERE / "support.lock", HERE / "target.lock", HERE / "results.lock"))
        if phase == "one":
            client.a.clear((HERE / "messages_two.lock", home() / "authors_two"))
    if mode == "--record":
        client.a.clear(outputs)
    if mode == "--check":
        inputs.extend(outputs)
    meter = client.runtime()
    gate = Gate(meter, phase, dest) if new else None
    protect(dest, inputs, outputs if mode == "--record" else (), gate)
    state = Round(phase, plan, document(file, plan["messages"]), read(opening).decode("ascii"))
    if new:
        version = gate.probe()
        need(version == dict(settings, arguments=list(limited.COMMAND)) and gate.turns == 0)
        print("checked", phase, 108, "unissued assignments", limited.STAMP, flush=True)
        if mode == "--ready":
            return
        dest.mkdir(mode=0o700)
    need(dest.is_dir() and dest.resolve() == dest)
    if not new:
        need((dest / "run.lock").is_file())
    with h.exclusive(dest / "run.lock"):
        if new:
            conduct(state, key, meter, gate, settings["executable"])
        else:
            payload, record = collect(phase, state, key, meter, dest, settings)
            put(outputs[0], payload, mode == "--record")
            print("closed", phase, put(outputs[1], record, mode == "--record"))


if __name__ == "__main__":
    run(sys.argv[1:])
