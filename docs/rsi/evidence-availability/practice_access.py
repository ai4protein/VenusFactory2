"""Exercise five rounds using generated journals and simulated replies. No real client is run."""
from contextlib import redirect_stdout
from datetime import datetime
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
from random import Random
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import access_packets as make
import access_dispatch as d
import access_charges as check
from availability import HERE, need, pack, put, read, sha
from test_access_oracle import draft
from test_forecasts import data

contract, schema = d.contract, d.schema


class Simulated:
    def __init__(self, raw, fault):
        answer = dict(type="item.completed", item=dict(type="agent_message", text=json.dumps(raw)))
        end = dict(type="turn.completed", usage=dict(input_tokens=208, output_tokens=75,
                   reasoning_output_tokens=20, cached_input_tokens=4))
        events = [dict(type="thread.started"), dict(type="turn.started"), *fault, answer, end]
        self.stdin, self.stdout, self.stderr = BytesIO(), BytesIO(b"".join(map(pack, events))), BytesIO()

    def wait(self, timeout):
        need(0 < timeout <= 1200)
        return 0

    def poll(self):
        return 0


def examples():
    return {k: data(122+i, groups=40 if i == 0 else 16+i) for i, k in enumerate(make.trials.ROLES)}


def fixture(g, history, prior, samples):
    opening = read(HERE/"writer.md").decode("ascii")
    sizes = {k: len(v) for k, v in samples.items()}
    messages, plan = make.generate(g, "1"*64, prior, history, samples, opening, sizes)
    return plan, messages, opening, sizes, history


def fake_replies(g):
    rng = Random(20290+g)
    values = {case: draft(rng).export() for batch in schema.groups(g) for case in batch}
    values[next(iter(values))]["rank"] = "invalid"
    return values


def exercise(g, params, *, fault=()):
    plan = params[0]
    meter = d.client.runtime()
    settings = d.client.a.read(d.h.PROBE)
    exe = str(Path(sys.executable).resolve())
    key = sha(pack(plan))
    state = d.Round(g, *params)
    offers = fake_replies(g)
    with TemporaryDirectory() as tmp, patch.dict(os.environ, {"CODEX_APP_RUNTIME_CLI_PATH": exe}):
        folder = Path(tmp).resolve()
        gate = d.Gate(meter, g, folder)

        def version(args, **kw):
            gate.process(exe, args, kw["cwd"], kw["env"])
            return settings["cli"].encode()

        def process(args, **kw):
            gate.process(exe, args, kw["cwd"], kw["env"])
            return Simulated(offers[gate.context.job], fault)

        with (patch.object(d.limited.subprocess, "check_output", side_effect=version) as verify,
              patch.object(d.limited.subprocess, "Popen", side_effect=process) as calls,
              patch.object(d.client, "binary", return_value=settings["executable"]),
              d.h.exclusive(folder/"run.lock"), redirect_stdout(StringIO())):
            d.deliver(state, key, meter, gate, settings["executable"])
            need(calls.call_count == verify.call_count == gate.turns == len(offers))
            need(gate.counter == len(state.jobs) and not gate.allowed)
            raw, seal = d.collect(g, d.Round(g, *params), key, meter, folder, settings)
            report = json.loads(raw)
            need([item["case"] for item in report["responses"]] == list(offers))
            need(report["responses"][0]["status"] == "invalid_expression")
            need(all(r["rule"] == offers[r["case"]] for r in report["responses"][1:]))
            return plan, report, json.loads(seal), settings, d.limited.STAMP


def trial():
    samples = examples()
    results, history = [], []
    previous = last = None
    for g in schema.ROUNDS:
        inputs = fixture(g, history, previous, samples)
        outputs = exercise(g, inputs)
        receipt = check.audit_round(g, *outputs, after=last)
        need(receipt["assignments"] == len(inputs[1]))
        need(receipt["status"] == dict(valid=len(inputs[1])-1, invalid_expression=1))
        last = datetime.fromisoformat(receipt["end"])
        stats = {k: inputs[0][k] for k in ("generation", "messages", "shortest", "longest", "different")}
        results.append(dict(**stats, count=len(inputs[1]), status=receipt["status"], programs=receipt["programs"]))
        history.extend(outputs[1]["responses"])
        previous = sha(pack(receipt))
    need(len(history) == len({r["case"] for r in history}) == schema.COUNT)
    return dict(synthetic=True, calls=0, articles=0, inputs=contract.sources(), waves=results, packets=len(history),
                replayed=sum(r["count"] for r in results), processed=len(history))


if __name__ == "__main__":
    need(len(sys.argv) == 2 and sys.argv[1] in ("--record", "--check"))
    if sys.argv[1] == "--record":
        contract.clear(1)
        need(not contract.LOCK.exists())
    report = trial()
    print("synthetic", report["processed"], "simulated", [x["status"] for x in report["waves"]])
    print("practice", put(contract.TRIAL, pack(report), sys.argv[1] == "--record"))
