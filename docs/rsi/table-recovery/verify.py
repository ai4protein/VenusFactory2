"""Check the archived sample and the policy replays offline."""
import json
from pathlib import Path

import crossed
import delayed
import replay
import report
from screen import need,pack,sha

ROOT=Path(__file__).resolve().parent
SOURCE="85612367e2a51f5aa902011b3e53115b70599e370dd12919d05aba320c4e25d4"
AUDIT="d2b7faaadf90744cb6b4ed4c9ea25a551a1479214fef4ae0c117b7abf06da9c2"
REFERENCE="5fd8dc1cc902ea2fb7e6a26bb17f028529114784a57a6a103953ed65fa3bc2a3"
HISTORY="d01df07bb1674dbf6362d46013b8e6293fa68b03d9e7210f2e87cb0a489599f4"
LATER="10398c935c9e78e206e375df2d1c8ee37e29731c0a1d410769438038a1819c8f"
FACTORIAL="b5ea0ee5b5ddf0b0489606444e811561c33b437b5a19232bd864386621ab807c"


def verified():
    raw=(ROOT/"screen.json").read_bytes()
    need(sha(raw)==SOURCE)
    old=json.loads(raw)
    raw=(ROOT/"sensitivity.json").read_bytes()
    need(sha(raw)==AUDIT)
    new=json.loads(raw)
    need(set(old["sources"])=={"PLAN.md","passages.py","screen.py","report.py"})
    for name,pin in old["sources"].items():
        need(sha((ROOT/name).read_bytes())==pin)
    need(sha((ROOT/"AUDIT.md").read_bytes())==new["protocol"])
    need(sha((ROOT/"audit.py").read_bytes())==new["code"])
    need(new["matches"]==256 and new["screen"]==SOURCE)
    need(new["documents"]==old["documents"])
    need(new["changes"]==dict(excluded_both=253,unchanged=3))
    for o in (old,new):
        count=o["events"]
        need(count["start"]==count["success"]+count["failed"])
        need(sha(pack(report.report(o)))==REFERENCE)
        need(not report.report(o)["advance"])
    print("Verified both screen decisions",REFERENCE)
    history=replay.study()
    later=delayed.run()
    matrix=crossed.run()
    need(history["source"]==replay.SOURCE)
    for out,digest in ((history,HISTORY),(later,LATER),(matrix,FACTORIAL)):
        need(sha(pack(out))==digest)
        print(digest)
    for i,arm in enumerate(crossed.ARMS):
        for name,table in matrix["scores"].items():
            if name.endswith("later"):
                score=later[arm][name]["scores"][-1]
            else:
                v=history["arms"][arm][name]["scores"][-1]
                score=[v["raw"],v["forced"]]
            need(table[3*i]==score)
            g2 = matrix["at_second"][name][3*i]
            if name.endswith("later"):
                need(g2==score)
            else:
                earlier=history["arms"][arm][name]["scores"][2]
                need(g2==[earlier["raw"],earlier["forced"]])
        for name in ("whole","split"):
            expected=history["arms"][arm][name+"_latest"]["scores"][:3]
            need(later[arm][name+"_same"]["scores"]==[[t["raw"],t["forced"]] for t in expected])
    print(sha(pack([SOURCE,AUDIT,REFERENCE,HISTORY,LATER,FACTORIAL])))


if __name__=="__main__":
    verified()
