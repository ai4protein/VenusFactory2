"""One-way evaluation stages. All 180 writing opportunities must be accounted for first."""
from __future__ import annotations

import sys

import editions as e
from editions import HERE, need, pack, sha, document, read
import admission
import allocation
import consumption
import forecast_ledger as ledger
import observation_set as observed
import plan


DESIGN = "21b813f1902144f1773654ec9c4be3096d0c6d3c2f985d2b391279853e22a4b0"
PLAN = HERE/"evaluation.lock"
INPUT = HERE/"observations.lock"
SEALED = HERE/"prediction.lock"
CHECKED = HERE/"replay.lock"
REVEALED = HERE/"outcomes.lock"
PROGRAMS = (
    "EVALUATION.md","observation_set.py","terminal_paths.py","verify_terminal.py",
    "forecast_ledger.py","test_terminal.py","test_forecast_ledger.py","fictional.py",
    "rehearse_forecasts.py","forecast_simulation.json","evaluation_gate.py","target_changes.py",
)


def accepted(token):
    need(type(token) is str and len(token) == 64)
    protocol = plan.locked(DESIGN)
    rows,_ = consumption.earlier(6,DESIGN,token,protocol)
    need(len(rows) == 180 and sum(x["usage"]["total_tokens"] is not None for x in rows) == 180)
    ledger.check_keys(rows)
    return rows


def specification(token,rows):
    trial = document(HERE/"forecast_simulation.json")
    need(trial["synthetic"] is trial["reread"] is True and trial["requests"] == 0)
    need(trial["projection"]["counts"]["histories"] == 41400)
    need(trial["sample"]["primary"] == 230 and trial["sample"]["target_changes_opened"] == 0)
    return dict(writing=DESIGN,final=token,programs=ledger.receipt(rows),
                scripts=e.ledger(HERE/f for f in PROGRAMS),targets=230,reserved=9,
                admission=plan.ENTRY,earlier=e.document(plan.AUDIT,plan.ENTRY)["split"])


def locked(token):
    spec = document(PLAN,token)
    public = accepted(spec["final"])
    need(spec == specification(spec["final"],public))
    return public


def files():
    return e.private()/"support.local",e.private()/"predictions.local",e.private()/"changes.local"


def ensure_closed(stage):
    source,values,truth = files()
    ordered = ((PLAN,), (source,INPUT), (values,SEALED), (CHECKED,), (truth,REVEALED))
    need(e.integer(stage,0,4))
    for group in ordered[stage:]:
        for path in group:
            need(not path.exists() and not path.is_symlink(),"stage already visited")


def data():
    dates,roles = allocation.allocation()
    report = document(plan.AUDIT,plan.ENTRY)
    need(report["split"] == allocation.seal(dates,roles))
    rows = document(e.private()/admission.TRAINING,report["data"])
    need(admission.assess(dates,roles,rows) == report)
    x,y = admission.parse(rows,roles)
    model = admission.development_model(roles,x,y)
    return dates,roles,model


def describe(key,dates,roles,record,model):
    trials = observed.build(dates,roles,record,model)
    months,dropped,shared = observed.dependency(dates,roles,trials)
    need(shared["primary"] == len(trials) == 230 and shared["dates"] == 165)
    need(shared["unavailable"] == 9 and len(shared["first_months"]) == 22)
    need(shared["union_first"] == 361 and 4 <= shared["union_second"] <= 131)
    summary = dict(evaluation=key,data=sha(pack(record)),sample=shared,sensitivity=sha(pack([months,dropped])))
    return summary,trials,months,dropped


def released(key):
    """Read the observation packet, without any terminal truth or manuscript file."""
    proof = document(INPUT,key)
    rows = locked(proof["evaluation"])
    dates,roles,model = data()
    fields = document(files()[0],proof["data"])
    computed,trials,months,dropped = describe(proof["evaluation"],dates,roles,fields,model)
    need(proof == computed)
    return rows,dates,roles,trials,months,dropped


def certificate(digest,observations,projection):
    need(projection["counts"]["histories"] == 41400 and projection["counts"]["targets"] == 230)
    return dict(prediction=digest,observations=observations,reader="independent",verified=projection["sha256"],
                counts=projection["counts"],target_changes_opened=0)


def certified(key):
    proof = document(CHECKED,key)
    sealed = document(SEALED,proof["prediction"])
    need(certificate(proof["prediction"],sealed["observations"],sealed["projection"]) == proof)
    return sealed


def calculate(stage,token,new):
    if new:
        ensure_closed(stage)
    pre,storage,_ = files()
    if stage == 0:
        # Read the entire program and usage chain before asking for any later metadata.
        rows = accepted(token)
        return plan.save(PLAN,specification(token,rows),new)
    if stage == 1:
        locked(token)
        dates,roles,model = data()
        metadata = observed.acquire(dates,roles)
        summary = describe(token,dates,roles,metadata,model)[0]
        need(plan.save(pre,metadata,new) == summary["data"])
        return plan.save(INPUT,summary,new)
    if stage == 2:
        rows,_,_,trials,_,_ = released(token)
        if new:
            projection = ledger.create(storage,trials,rows)
        else:
            prior = document(SEALED)
            need(prior["observations"] == token)
            projection = ledger.replay(storage,trials,rows,prior["projection"])
        return plan.save(SEALED,dict(observations=token,projection=projection),new)
    need(stage == 3)
    frozen = document(SEALED,token)
    reference = frozen["observations"]
    rows,_,_,trials,_,_ = released(reference)
    verified = ledger.replay(storage,trials,rows,frozen["projection"])
    return plan.save(CHECKED,certificate(token,reference,verified),new)


def main(args):
    stages = ("specification","inputs","predict","certify")
    need(__debug__ and len(args) == 3 and args[0] in ("--record","--check") and args[1] in stages)
    sys.addaudithook(e.offline)
    token = args[2]
    need(plan.schedule.digest(token) == token)
    result = calculate(stages.index(args[1]),token,args[0] == "--record")
    print(args[1],result)


if __name__ == "__main__":
    main(sys.argv[1:])
