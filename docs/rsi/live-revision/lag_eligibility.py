"""Assemble the blinded census and bind it to the full history before estimating delays."""
from collections import Counter
import json
import sys

import lag_collect
import lag_frame
import lag_screen
import prior_venues
import history
import residue
import screen
from reader import digest, require, save, wire

HERE, CACHE = lag_frame.HERE, lag_frame.PRIVATE


def reference():
    schema_log, extra = lag_frame.run(False)
    refs = screen.schema() | extra
    previous = residue.load()
    source = json.loads((lag_frame.LINKS/"screen.json").read_bytes())
    prior = history.load()
    require(history.summary(prior)==source["history"],"historical inventory changed")
    inventories, summaries = prior_venues.inventory()
    report = dict(history=source["history"], probes=digest(wire(sorted(refs))),
                  probe_log=digest(wire(schema_log)), version_families=json.loads(
                     (lag_frame.LINKS/"residue.json").read_bytes())["inventory"],
                  previous_eligible=len(previous.eligible_venues),
                  previous_discarded=len(previous.excluded_venues),
                  previous_union=len(previous.eligible_venues|previous.excluded_venues),
                  surveys=summaries,survey_union=len(set().union(*inventories.values())))
    save(HERE/"prior_domains.json",report)
    print("Prior records",len(prior[0]),"prior venue exclusions",
          len(prior[3]|previous.eligible_venues|previous.excluded_venues),
          "survey venues",report["survey_union"],flush=True)
    return (prior,refs,previous), inventories, report


def main():
    import audit_lag
    audit_lag.verify_closed()
    rows, receipt = lag_collect.collect(False)
    inputs, surveys, prior_info = reference()
    keep, counts = lag_screen.screen(rows,*inputs)
    keys = [r["venue"] for r in keep]
    overlap = prior_venues.summarize(keys,surveys,inputs[0][4])
    tally = Counter(keys)
    require(len(rows)==receipt["count"] and overlap["known"]["records"]==len(keep)
            and overlap["known"]["journals"]==len(tally),"population")
    inventory = dict(collection=digest(wire(receipt)),prior=digest(wire(prior_info)),
                     eligible=digest(wire(keep)),flow=counts,overlap=overlap,
                     available={str(n):sum(i>=n for i in tally.values())
                                for n in (1,2,3,4,5,6,8,10,12,16,20,40)})
    save(CACHE/"eligible.json",keep)
    save(HERE/"lag_population.json",inventory)
    print("flow",counts["flow"],"journals",inventory["available"],
          "outside all",overlap["outside_surveys_and_training"],flush=True)
    return inventory


if __name__=="__main__":
    require(sys.argv[1:] in ([],["--reference"]),"argument")
    reference() if sys.argv[1:] else main()
