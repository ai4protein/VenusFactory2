"""Pre-assigned sensitivity analysis for previous training venue overlap."""
import argparse
import json

import numpy as np

from partition import load_folds, TEST, frozen
from enroll import hashes, source, split, PRIVATE, HERE, require
import trajectories as t


def record():
    require(not (PRIVATE/"routing.json").exists(),"Allocation phase has ended")
    groups,roster = load_folds()
    frozen()
    require(roster==source.read(HERE/"roster.json"),"Roster changed")
    previous = {r["journal"] for r in split.allocation(split.load_inputs())["train"]}
    require(hashes(previous)==source.read(HERE/"inventory.json")["history"]["pilot_training_hash"],
            "Unknown prior fitting journals")
    flags = {}
    for name in TEST:
        journals = list(dict.fromkeys(r["journal"] for r in groups[name]))
        flags[name] = [j not in previous for j in journals]
        require(sum(flags[name])==roster[name]["fresh"],"Journal alignment")
    source.save(PRIVATE/"freshness.json",source.encoded(flags))
    print({k:sum(v) for k,v in flags.items()})


def describe(panel,ledger,flags):
    counts = panel["blocks"]
    require(len(flags)==len(counts) and all(type(x) is bool for x in flags)
            and 0<sum(flags)<len(flags),"Subset mismatch")
    rows = t.source_rows(panel,"adjusted")
    subset = np.asarray(flags)
    report = {}
    for k,mask in (("previous",~subset),("fresh",subset)):
        report[k] = dict(journals=int(mask.sum()),blocks=int(np.asarray(counts)[mask].sum()),means={})
    for arm in t.LINEAGES:
        for g in t.ROUNDS:
            bank = t.programs(ledger,arm,g,"installed")
            gains = t.paired_gains(rows,bank)
            scores = t.effects(gains,t.d.judge(bank,gains),counts)
            for k,mask in (("previous",~subset),("fresh",subset)):
                report[k]["means"][f"{arm}/G{g}"] = {a:float(z[:,mask].mean()) for a,z in scores.items()}
    return report


def review():
    import assess
    ledger,_ = assess.approved()
    spec = assess.run.read(HERE/"assessment.json")
    require(spec["campaign"]==assess.run.digest(HERE/"campaign.json"),"Different campaign")
    flags = assess.run.read(HERE/"freshness.json")
    panel = {k:assess.panel_from(HERE,spec,k,0) for k in TEST}
    print(json.dumps({k:describe(panel[k],ledger,flags[k]) for k in TEST},sort_keys=True,allow_nan=False))


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--record",action="store_true")
    record() if parser.parse_args().record else review()
