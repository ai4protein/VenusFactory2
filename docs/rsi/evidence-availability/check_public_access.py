"""Public readback without the service client, original article pages or private receipts."""
from collections import Counter, defaultdict
from pathlib import Path
import os
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2]
sys.path.insert(0, str(BASE/"src"))

import access_assessment as study
import access_schema as schema
import access_usage as usage
import verify_access_score as independent
from availability import document, need, pack, read


def restrict(event, args):
    """The public checker requires no service, client or private record."""
    if event in ("subprocess.Popen", "socket.connect", "socket.getaddrinfo", "os.system", "os.exec"):
        raise PermissionError("public files only")
    if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
        path, _, flags = args
        if int(flags or 0) & (os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_TRUNC | os.O_CREAT):
            raise PermissionError("read only")
        location = Path(os.path.abspath(os.fsdecode(path)))
        if not location.is_relative_to(BASE) or location != location.resolve():
            raise PermissionError("unlisted directory")


def budget(records):
    total = usage.summary(records)
    need(pack(total) == read(usage.REPORT))
    need(usage.programs(records) == read(usage.TABLE))
    count = total["aggregate"]
    parts = count["total"]
    need(count["n"] == 156 and count["valid"]+count["invalid"] == 156)
    need(count["n"] == count["requested"]["gpt-6.3-astra"] == count["effort"]["ultra"])
    need(len(total["cells"]) == 13 and all(cell["n"] == 12 for cell in total["cells"].values()))
    need(parts["total_tokens"] == sum(x["usage"]["total_tokens"] for x in records))
    if parts["input_tokens"] is not None and parts["output_tokens"] is not None:
        need(parts["input_tokens"]+parts["output_tokens"] == parts["total_tokens"])
    return count


def arithmetic(files, task_size):
    counts = defaultdict(Counter)
    n = 0
    for row in independent.rows(files["cells"]):
        key = row["arm"], int(row["generation"])
        counts[key].update({metric: int(row[metric]) for metric in (
            "J", "J_regret", "E_steps", "E_regret", "J_zero", "J_blind", "E")})
        n += 1
    need(n == 180*task_size and len(counts) == 15)
    seen = set()
    for row in independent.rows(files["actions"]):
        key = row["arm"], int(row["generation"])
        k = key, row["version"], int(row["turn"])
        need(k not in seen and key in counts)
        seen.add(k)
        v = {label: int(number) for label, number in row.items() if label not in ("arm", "version")}
        need(v["n"] == 12*task_size*(1 if v["turn"] else 4))
        need(v["keep"]+v["install"]+v["return"] == v["n"])
        need(v["install"] <= v["offered_install"] and v["return"] <= v["offered_return"])
        need(v["cost"] == sum(v["cost_"+p] for p in independent.ACTIONS))
        need(v["regret"] == sum(v["regret_"+p] for p in independent.ACTIONS))
        need(v["gain"] == v["gain_install"]+v["gain_return"])
        if v["turn"] == 0:
            totals = counts[key]
            label = row["version"]
            if label in ("common", "active"):
                score, regret = ("J", "J_regret") if label == "common" else ("E_steps", "E_regret")
                need(totals[score] == v["cost"] and totals[regret] == v["regret"])
            if label in ("common_no_credit", "common_no_outcomes"):
                need(totals[independent.NAMES[label]] == v["cost"])
            if label == "terminal":
                need(v["generation"] == 5 and totals["E"] == v["cost"])
    need(len(seen) == 5*(15*len(independent.NAMES)+3))
    previous = set()
    for row in independent.rows(files["changes"]):
        arm, g = row.pop("arm"), int(row.pop("generation"))
        label, turn = row.pop("version"), int(row.pop("turn"))
        key = arm, g, label, turn
        need(key not in previous)
        previous.add(key)
        d = {k: int(x) for k, x in row.items()}
        need(d["n"] == sum(d[k] for k in independent.CHANGES[1:5]) == sum(d[k] for k in independent.CHANGES[5:9]))
        if turn == 0:
            origin = counts[arm, g]
            if label in ("common_no_credit", "common_no_outcomes"):
                other = origin[independent.NAMES[label]]
            else:
                other = counts[arm, {"first": 1, "third": 3, "previous": g-1}[label]]["J"]
            need(d["gain"] == d["improvement"]-d["loss"] == other-origin["J"])
    need(len(previous) == 3*5*(10+4+2+1))
    seen = set()
    for row in independent.rows(files["horizons"]):
        key = row["arm"], row["option"], row["subset"], row["turn"]
        need(key not in seen)
        seen.add(key)
        need(sum(int(row[k]) for k in independent.TIMES[1:10]) == int(row["n"]))
        if row["turn"] == "4":
            need(row["next_gain"] == row["final_gain"])
    need(len(seen) == 48)


def run(args):
    need(len(args) == 1 or len(args) == 2 and args[1] == "--packets")
    key = schema.digest(args[0])
    sys.addaudithook(restrict)
    measurement, sample, outcomes, records, archive, plan = independent.evidence(key)
    copy, frozen, labels = study.evaluated(measurement["release"])
    need(copy == sample and archive == frozen and outcomes == labels)
    sealed, official = usage.approved(plan["completed"])
    need(official == records and sealed["signature"] == plan["writing"])
    costs = budget(records)
    print("verified writing", costs["valid"], "valid", costs["invalid"], "invalid",
          costs["total"]["total_tokens"], "measured tokens", flush=True)
    for task, info in measurement["tasks"].items():
        n = plan["groups"][task]
        tables = {k: read(HERE/f"{k}_{task}.csv", dig) for k, dig in info["files"].items()}
        arithmetic(tables, n)
        need(info["summary"] == dict(cells=n*180, positions=n, later=sum(map(sum, labels[task])),
                                     earlier=sum(sum(v["known"]) for v in sample["tasks"][task])))
        print("verified assessment summaries", task, n, n*180, flush=True)
    if len(args) == 2:
        prior = document(study.schedule.AUDIT, plan["teaching"])
        evidence = study.messages(records, plan["writing"], sample, prior)
        origin = document(study.OBSERVED, archive["observed"])
        need(evidence == origin["messages"])
        print("recreated messages in all five rounds")


if __name__ == "__main__":
    run(sys.argv[1:])
