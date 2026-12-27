"""Portable public replay using the Python standard library only."""
import json

import collection
import pilot
import sample
from access import ROOT, need, pack, sha
from campaign import code, sealed

PILOT = "39b757c154678dc8ce8b003cd56ca03eaf8b72a14ed9a162968aa43928b7cac4"
PROTOCOL = "602401a44529203d58517a641b24ddbf0690bbf94db37cff27e77e88046141d4"
METHODS = "eb4088b41e27c9a3f1dfaeb98eb3c3464eb4c4198cc68530753a2ed2cb61d99b"
SPLIT = "f642db7ffba96972c88336ae0c57a8b8f53b9bba5b9a4413de4272a22356f5f5"


def read(name):
    raw = (ROOT/name).read_bytes()
    value = json.loads(raw)
    need(pack(value)==raw)
    return value


def study():
    need(sample.pin()==PROTOCOL and sha(pack(code()))==METHODS)
    earlier = sealed(ROOT/"pilot.json",PILOT)
    need(earlier["lock"]==pilot.pin() and earlier["results"]["advance"])
    need(earlier["results"]==pilot.support(earlier["rows"],earlier["groups"]))
    failed = read("open_flow.json")
    prior = read("open_access.json")
    need(collection.check(prior,failed)==271792 and not failed["capacity"]["advance"])
    need(prior["checkpoints"][-1]["seal"]=="f011781732c053b22232b87ba1f48fce088793d38a85ff1ba5ff82556c957aa5")
    need(failed["protocol"]=="4b15a1362b8be86abbd8c6c46c55d8fbe6ee7df4d9df3941051c92a8b3837fc0" and failed["pilot"]==PILOT)
    incomplete = read("incomplete.json")
    stop = incomplete["incomplete"][-1]
    need((stop["expected"],stop["cumulative"],stop["n"])==(5280,5279,0))
    need(incomplete["events"]["acquisition_error"]==1)
    need(incomplete["checkpoints"][-1]["pin"]=="78b33c64d2e4d07f13ee93360363c9897941f71e25411b9fd96df2233773b87d")
    index = read("flow.json")
    current = read("index_access.json")
    n = collection.check(current,index)
    need(current["checkpoints"][-1]["seal"]==SPLIT)
    need(index["protocol"]==PROTOCOL and index["pilot"]==PILOT)
    years = tuple(p["year"] for p in index["panels"])
    need(years==sample.YEARS)
    need(not set(years).intersection(p["year"] for p in failed["panels"]))
    need(not set(years).intersection(pilot.YEARS))
    print("Earlier screen",len(earlier["rows"]),"outlets")
    print("Open frame rejected", [p["score"] for p in failed["panels"]])
    print("Other records", n, "scored outlets", [p["score"] for p in index["panels"]])
    return index


def main():
    index = study()
    need(not index["capacity"]["advance"])
    print("No writer dispatch")
    print(sha(pack(index)))


if __name__=="__main__":
    main()
