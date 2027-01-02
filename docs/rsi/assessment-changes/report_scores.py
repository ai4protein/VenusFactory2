"""Bind analysis to the numerical forecast ledger or rerun from published aggregates."""
from hashlib import sha256
import sys

import editions as e
from editions import need,pack,sha,document,HERE
import action_changes
import evaluation_gate as gate
import monthly
import public_scores
import target_changes

BINDING = HERE/"analysis.lock"
RESULT = HERE/"statistics.lock"
CELLS = HERE/"cells.csv"
CHANGES = HERE/"transitions.json"
DERIVED = ("statistics.json","trajectories.json","estimates.csv","actions.csv","scores.csv")
SCRIPTS = ("STATISTICS.md","terminal_cost.py","verify_cost.py","monthly.py","artificial_table.py",
           "estimands.py","crossed_intervals.py","recompute_intervals.py","action_changes.py",
           "evidence_tests.py","test_monthly.py","public_scores.py","report_scores.py",
           "test_public_scores.py")


def specification():
    gate.plan.locked(gate.DESIGN)
    files = [HERE/f for f in (*SCRIPTS,*gate.PROGRAMS)]
    return dict(design=gate.DESIGN,analysis=e.ledger(files),aggregates=[CELLS.name,CHANGES.name],
                reports=list(DERIVED),grid=180,targets=230,draws=50000)


def analysis(token):
    need(document(BINDING,token) == specification())
    return token


def provenance(outcome):
    outcome_record = document(gate.REVEALED,outcome)
    proof = document(gate.CHECKED,outcome_record["replay"])
    sealed = gate.certified(outcome_record["replay"])
    earlier = document(gate.INPUT,sealed["observations"])
    programs = gate.locked(earlier["evaluation"])
    need(sealed["projection"]["writing"] == gate.ledger.receipt(programs))
    need(outcome_record["manuscripts"] == outcome_record["changed"]+outcome_record["stable"] == 230)
    need(proof["target_changes_opened"] == 0 and proof["counts"]["histories"] == 41400)
    need(earlier["sample"]["target_changes_opened"] == 0)
    return outcome_record,sealed,earlier


def checked_rows(file,status,labels,changes):
    digest,length = sha256(),0
    for i,(obj,raw) in enumerate(gate.ledger.stream(file)):
        need(i < len(labels) and obj["index"] == i)
        digest.update(raw)
        length += len(raw)
        changes.accumulate(obj["programs"],labels[i])
        yield obj
    need(status["bytes"] == length and status["sha256"] == digest.hexdigest())


def aggregate(outcome):
    details,sealed,source = provenance(outcome)
    _,_,_,_,months,omit = gate.released(sealed["observations"])
    _,rows,flags = gate.files()
    labels = document(flags,details["ordered"])
    need(details == target_changes.outcome_details(details["replay"],labels))
    changes = action_changes.Switches()
    records = checked_rows(rows,sealed["projection"],labels,changes)
    grouped = monthly.aggregate(records,labels,months,omit)
    monthly.validate(grouped,source["sample"])
    totals = monthly.total(grouped[str(i)] for i in range(monthly.MONTHS))
    return monthly.export(grouped),changes.audit(totals),source["sample"]


def release(method,outcome,tabular,transitions,sample):
    files = public_scores.reproduce(tabular,transitions,sample)
    need(tuple(files) == DERIVED)
    outputs = {CELLS.name:tabular,CHANGES.name:pack(transitions),**files}
    citations = {k:sha(v) for k,v in outputs.items()}
    return outputs,dict(method=method,outcomes=outcome,files=citations)


def commit(method,outcome,new):
    method = analysis(method)
    if new:
        for file in (CELLS,CHANGES,RESULT,*(HERE/s for s in DERIVED)):
            need(not file.exists() and not file.is_symlink(),"prior statistical release")
    outputs,statement = release(method,outcome,*aggregate(outcome))
    for name,data in outputs.items():
        dest = HERE/name
        if new:
            e.put(dest,data)
        need(e.read(dest) == data)
    return gate.plan.save(RESULT,statement,new)


def check_public(token):
    statement = document(RESULT,token)
    method = analysis(statement["method"])
    outcome = statement["outcomes"]
    _,_,receipt = provenance(outcome)
    table = e.read(CELLS,statement["files"][CELLS.name])
    transitions = document(CHANGES,statement["files"][CHANGES.name])
    outputs,check = release(method,outcome,table,transitions,receipt["sample"])
    need(statement == check,"different results from monthly cells")
    for name,raw in outputs.items():
        need(e.read(HERE/name) == raw)
    return token


def main(args):
    need(__debug__ and args)
    sys.addaudithook(e.offline)
    if args == ["--bind"]:
        gate.ensure_closed(4)
        need(not RESULT.exists())
        print("analysis",gate.plan.save(BINDING,specification(),True))
    elif args[0] == "--public" and len(args)==2:
        print("verified",check_public(gate.plan.schedule.digest(args[1])))
    else:
        need(len(args)==3 and args[0] in ("--record","--check"))
        method,outcome = map(gate.plan.schedule.digest,args[1:])
        print("results",commit(method,outcome,args[0]=="--record"))


if __name__ == "__main__":
    main(sys.argv[1:])
