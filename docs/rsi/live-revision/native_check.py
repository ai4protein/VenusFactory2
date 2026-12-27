"""Cross-check the application library using the exact public literature panels."""
from fractions import Fraction as Q
import json
import sys

import gate
import loop
import lag_transfer
from reader import require, digest, save, wire

sys.path.insert(0,str(loop.BASE.parents[2]/"src"))
from agent.scientist.evidence_lab import offline_replay as library


def forecast(rule, episode):
    state = library.State(program=rule)
    written = ()
    for offers in episode:
        entry = state.begin(tuple(r[:2] for r in offers))
        trial = entry.trial(tuple(r[2] for r in offers))
        state = trial.finish(tuple(r[3] for r in offers))
        results = state.history[-4:]
        require(len(results)==4 and entry.admit==tuple(z.tried for z in results)
                and trial.forced==tuple(z.continuation for z in results)
                and trial.actions==tuple(z.action for z in results),"staging")
        written += tuple(gate.Outcome(r.early,r.tried,r.continuation,r.b,r.c) for r in results)
        require(state.program.to_data()==rule,"unrequested installation")
    return written


def compare(report,bank,transfer):
    historical = loop.data()
    comparisons = trials = failures = 0
    for label,line in report["paths"].items():
        state = library.State()
        for i,r in enumerate(line["path"],1):
            require(state.program.to_data()==r["incumbent"],"native incumbent")
            baseline = forecast(r["incumbent"],historical[i])
            require(gate.account(baseline)==r["before"],"native original opportunities")
            comparisons += 20
            tree = report["slots"][r["slot"]]["program"]
            if tree is None:
                require(r["action"]=="F","missing attempt")
                state = state.failed()
                failures += 1
            else:
                candidate = forecast(tree,historical[i])
                require(gate.account(candidate)==r["after"],"native child opportunities")
                comparisons += 20
                x,y,b,c = loop.contrast(baseline,candidate)
                require(list(map(str,(x,y,b,c)))==r["offers"],"native signals")
                entry = state.begin(((x,y),),proposal=tree)
                trial = entry.trial((b,))
                state = trial.finish((c,))
                last = state.history[-1]
                require(gate.pack(last)==r["decisions"]["self"] and r["action"]==last.action and
                        Q(r["realized"])==Q(r["base"])+last.gain,"native replacement")
                trials += 1
            require(state.program.to_data()==r["installed"],"native child assignment")
        require(len(state.history)==sum(i["action"]!="F" for i in line["path"]),"missing history")
    programs,_ = lag_transfer.inventory(report)
    predictions = 0
    for p,res in zip(bank["panels"],transfer["panels"],strict=True):
        for key,program in programs.items():
            episode = lag_transfer.episode(p["windows"])
            forecasted = forecast(program,episode)
            expected = res["rules"][key]["results"]["full"]
            require(lag_transfer.score(p["windows"],forecasted)==expected,"native calendar")
            predictions += len(forecasted)
    return dict(pilot=digest(wire(report)),transfer=digest(wire(transfer)),paths=len(report["paths"]),
                replacement_decisions=trials,failed=failures,historical_actions=comparisons,
                calendar_actions=predictions,distinct_installed=len(programs))


if __name__=="__main__":
    output = compare(*(json.loads((loop.BASE/(name+".json")).read_bytes())
                        for name in ("pilot","lag_panel","lag_transfer")))
    save(loop.BASE/"native.json",output)
    print(output)
