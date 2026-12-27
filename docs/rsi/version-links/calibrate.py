"""Synthetic preflight only. No collection or live study imports."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import sys

import delivery
import edits
from reader import BASE, PRIVATE, digest, wire, save, require

FOLDER = PRIVATE/"calibration"
FIELDS = ("hypothesis","rationale","falsifier","program")
WAVES = (("single-a",), ("parallel-a","parallel-b","parallel-c"), ("single-b",))
STOP = {"model_mismatch","model_unavailable","effort_mismatch","unexpected_tool","desktop_unavailable"}


def prompt():
    # Repeated deterministic test cases, with no document features.
    summaries = [[12+(i%19),round((i%5)/10,2),round((4-i%9)/10,2),round((2+i%6)/10,2),
                  *[(i+j)%7-3 for j in range(4)]] for i in range(20)]
    return (BASE/"calibration.txt").read_text(encoding="utf-8")+wire(summaries).decode()


def run_one(key,live):
    path = FOLDER/(key+".json")
    require(not path.is_symlink() and not path.with_suffix(".pending").exists(),"interrupted call")
    if not path.exists():
        require(live,"incomplete study")
        delivery.invoke(path,key,prompt(),FIELDS,timeout=720)
    row = json.loads(path.read_bytes())
    require(row["id"]==key and row["prompt"]==prompt() and row["prompt_sha256"]==digest(prompt())
            and row["timeout_limit"]==720 and row["requested"]==delivery.MODEL and
            row["effort"]==delivery.EFFORT,"prompt or profile changed")
    public = {k:row.get(k) for k in (*delivery.COUNTERS,"cost_usd","actual_model","version",
              "error","events","reconnections","https_retry","seconds","turn_completed_seconds",
              "completed_by_360s","answer_sha256","started","finished","problems","exit")}
    if row["error"] is None:
        require(digest(row["raw"])==row["answer_sha256"],"answer changed")
        try:
            answer = json.loads(row["raw"],object_pairs_hook=edits.unique)
            tree = edits.parse(answer["program"])
            public["formula_digest"] = digest(wire(tree))
        except (ValueError,KeyError,TypeError):
            public["error"]="invalid_program"
    public["receipt"] = digest(path.read_bytes())
    return public


def run(live):
    if live:
        FOLDER.mkdir(parents=True,exist_ok=True)
    require(FOLDER.is_dir() and not FOLDER.is_symlink(),"no folder")
    keys = {k+".json" for w in WAVES for k in w}
    require({p.name for p in FOLDER.iterdir()}<=keys,"incomplete or extra entry")
    out = {}
    for wave in WAVES:
        with ThreadPoolExecutor(max_workers=len(wave)) as pool:
            jobs = {k:pool.submit(run_one,k,live) for k in wave}
            for k,job in jobs.items():
                row = out[k] = job.result()
                print(k,row["error"],row["seconds"],row["total_tokens"],row["completed_by_360s"],flush=True)
        if any(STOP.intersection(out[k]["problems"]) for k in wave):
            break
    totals = {}
    for c in delivery.COUNTERS:
        values = [r[c] for r in out.values() if r[c] is not None]
        totals[c] = dict(known=sum(values),unknown=len(out)-len(values))
    valid = len(out)==5 and all(r["error"] is None and r["total_tokens"] is not None for r in out.values())
    result = dict(synthetic=True,requested=delivery.MODEL,effort=delivery.EFFORT,seconds_limit=720,
                  waves=WAVES,prompt_digest=digest(prompt()),totals=totals,passed=valid,slots=out,
                  errors=dict(Counter(r["error"] for r in out.values() if r["error"])))
    save(BASE/"calibration.json",result)
    print("passed",valid,totals,flush=True)


if __name__=="__main__":
    require(sys.argv[1:] in ([],["--live"]),"unexpected flag")
    run("--live" in sys.argv)
