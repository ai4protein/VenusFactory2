"""Run only the registered development loop, or replay it without model access."""
import json
import sys

import loop
import check_calibration
import correction
import delivery_bank
from reader import digest, require, save, wire

LOCK = loop.BASE/"pilot_lock.json"
DONE = loop.BASE/"pilot.json"
STOP = loop.BASE/"pilot_stop.json"


def prior(folder, meta):
    require(folder.is_dir() and not folder.is_symlink(),"folder")
    actual = {f.name for f in folder.iterdir()}
    seen = set()
    for wave in meta["waves"]:
        names = {k+".json" for k in wave}
        if not names & actual:
            break
        require(names <= actual,"partial wave")
        seen.update(names)
    require(actual == seen,"unexpected wave or interruption")


def main(mode):
    episodes = loop.data()
    meta = loop.registration()
    if mode=="--register":
        require(not any(p.exists() or p.is_symlink() for p in (loop.BANK,DONE,STOP)), "prior work")
        check_calibration.verify_file(loop.gate.LINKS/"calibration.json")
        save(LOCK,meta)
        return
    require(LOCK.is_file() and not LOCK.is_symlink() and loop.read(LOCK)==wire(meta),"pilot lock")
    live = mode=="--live"
    replay = mode=="--replay"
    if live:
        check_calibration.verify_file(loop.gate.LINKS/"calibration.json")
        require(not any(p.exists() or p.is_symlink() for p in (DONE,STOP)), "study closed")
        loop.BANK.mkdir(parents=True,exist_ok=True)
    if replay:
        require(DONE.exists()!=STOP.exists(),"missing or conflicting reports")
        saved = json.loads(loop.read(DONE if DONE.exists() else STOP))
    else:
        prior(loop.BANK,meta)

    def batch(questions):
        if replay:
            return {k:saved["slots"][k] for k in questions}
        require(loop.registration()==meta,"source change")
        jobs = delivery_bank.run(loop.BANK,questions,live,correction.parse)
        for key,r in jobs.items():
            print(key,r["error"],r["total_tokens"],r["seconds"],flush=True)
        return jobs

    result = loop.run(episodes,batch)
    result["lock"] = digest(wire(meta))
    require(loop.registration()==meta,"study drift")
    if replay:
        require(wire(result)==wire(saved),"replay mismatch")
    else:
        require({p.name for p in loop.BANK.iterdir()}=={k+".json" for k in result["slots"]},
                "unrecorded slot")
        save(STOP if result["stopped"] else DONE,result)
    print("stopped",result["stopped"],result["budget"],flush=True)


if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("--register","--live","--verify-private","--replay"),
            "argument")
    main(sys.argv[1])
