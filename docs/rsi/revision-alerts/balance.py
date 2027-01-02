"""Rehearse 153 numerical assignments with synthetic articles and an in-memory client."""
from contextlib import redirect_stdout
from datetime import datetime
from io import StringIO
import os
from pathlib import Path
from random import Random
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from source import AREA
from study_runtime import editions as e
from editions import need, sha, pack
import trial_packs as compose
import routing as schedule
import alert_protocol as plan
import usage as consumption
import issue as d
from test_baselines import artificial, periods, ref
from practice_access import Simulated
from test_access_oracle import draft


def fixture():
    report, material = ref.teaching(periods.partition(*artificial())["teaching.local"])
    need(report["admitted"] and material is not None)
    return material


def offers(g):
    rng = Random(36150+g)
    replies = {case:draft(rng).export() for batch in schedule.groups(g) for case in batch}
    replies[next(iter(replies))]["rank"] = "unsupported"
    return replies


def simulate(g, manifest, texts, opening, previous, *, faults=()):
    meter = d.client.runtime()
    settings = d.client.a.read(d.h.PROBE)
    exe = str(Path(sys.executable).resolve())
    token = sha(pack(manifest))
    roster = d.Round(g,manifest,texts,opening,previous)
    replies = offers(g)
    with TemporaryDirectory() as tmp, patch.dict(os.environ,{"CODEX_APP_RUNTIME_CLI_PATH":exe}):
        folder = Path(tmp).resolve()
        gate = d.Gate(meter,g,folder)

        def version(args, **kw):
            gate.process(exe,args,kw["cwd"],kw["env"])
            return settings["cli"].encode()

        def process(args, **kw):
            gate.process(exe,args,kw["cwd"],kw["env"])
            return Simulated(replies[gate.context.job],faults)

        with (patch.object(d.limited.subprocess,"check_output",side_effect=version) as checks,
              patch.object(d.limited.subprocess,"Popen",side_effect=process) as calls,
              patch.object(d.client,"binary",return_value=settings["executable"]),
              d.h.exclusive(folder/"run.lock"),redirect_stdout(StringIO())):
            d.deliver(roster,token,meter,gate,settings["executable"])
            need(calls.call_count == checks.call_count == gate.turns == len(replies))
            need(gate.counter == len(roster.jobs) and not gate.allowed)
            replay = d.Round(g,manifest,texts,opening,previous)
            result,proof = d.collect(g,replay,token,meter,folder,settings)
            rows = result["responses"]
            need([r["case"] for r in rows] == list(replies))
            need(rows[0]["status"] == "invalid_expression" and rows[0]["rule"] is None)
            need(all(r["rule"] == replies[r["case"]] for r in rows[1:]))
            return manifest,result,proof,settings,d.limited.STAMP


def first():
    opening = e.read(AREA/"writer.md").decode("ascii")
    spec,texts,records = compose.generate(1,"1"*64,None,[],fixture(),opening,{})
    need(all(v is None for v in records.values()))
    return spec,texts,opening,[]


def run_trial():
    opening = e.read(AREA/"writer.md").decode("ascii")
    dataset = fixture()
    rows,reports,stages = [],{},[]
    previous = watermark = None
    for g in schedule.ROUNDS:
        spec,texts,memory = compose.generate(g,"1"*64,previous,rows,dataset,opening,reports)
        results = simulate(g,spec,texts,opening,rows)
        decision = consumption.reconcile(g,*results,after=watermark)
        need(decision["assignments"] == len(texts))
        need(decision["status"] == dict(valid=len(texts)-1,invalid_expression=1))
        need(decision["tokens"] == len(texts)*283)
        keep = {k:spec[k] for k in ("generation","messages","shortest","longest","different")}
        stages.append(dict(**keep,assignments=len(texts),status=decision["status"],
                           programs=decision["programs"],reports=sha(pack(memory))))
        watermark = datetime.fromisoformat(decision["end"])
        previous = sha(pack(decision))
        rows.extend(results[1]["responses"])
        reports.update(memory)
    need(len(rows) == len(reports) == len({r["case"] for r in rows}) == schedule.COUNT)
    return dict(synthetic=True,requests=0,generated=len(rows),verified=sum(s["assignments"] for s in stages),
                waves=stages,sources=plan.sources())


if __name__ == "__main__":
    need(len(sys.argv) == 2 and sys.argv[1] in ("--record","--check"))
    sys.addaudithook(e.offline)
    new = sys.argv[1] == "--record"
    if new:
        plan.clear(1)
        need(not plan.PRACTICE.exists() and not plan.LOCK.exists())
    report = run_trial()
    print("simulated",report["generated"],[v["status"] for v in report["waves"]])
    print("simulation",plan.save(plan.PRACTICE,report,new))
