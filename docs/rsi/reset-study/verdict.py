"""Reconcile public counts and receipts only. This is not an outcome loader."""
from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
LOG = "2e7196d1e370bbadb51a6b9973fb61dde935d72ef6f2f81c700883905885dff8"
CENSUS = "c59fed79d1f04afedfb47271c191ee6e3fa63d72a2b0c6ca415e06dc3ec2a207"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def raw(name):
    return (HERE/name).read_bytes().replace(b"\r\n",b"\n")


def check_log(blob):
    seen, recovered = set(), []
    failed, pending, last = [], None, None
    for line, s in enumerate(blob.splitlines(), 1):
        row = json.loads(s)
        stamp = datetime.fromisoformat(row["at"])
        require(stamp.tzinfo and (last is None or last<=stamp), "timestamps")
        last = stamp
        require(row["endpoint"] == ("esearch" if line<=234 else "efetch"), "phase")
        key = row["request"]
        require(re.fullmatch("[0-9a-f]{64}",key) and key not in seen, "request identity")
        require((pending is None and row["attempt"]==1)
                or (pending==key and row["attempt"]==2), "nonidentical or out-of-order retry")
        if "error" in row:
            require(pending is None and "projected" not in row, "inconsistent failed request")
            failed.append(dict(line=line, error=row["error"], status=row.get("status")))
            pending = key
        else:
            require(all(re.fullmatch("[0-9a-f]{64}",row[k]) for k in ("response","projected")),
                    "missing successful projection")
            seen.add(key)
            if pending:
                recovered.append(line)
            pending = None
    require(pending is None and len(failed)==len(recovered), "unrecovered request")
    return dict(success=len(seen),failed=failed,recovered=recovered)


def screen(capacity, power):
    floor = 12*5*6 + 2*17*6
    full = floor + 2*12*6
    base = capacity["capable"] >= floor and capacity["train"] >= 2500
    require(capacity["eligible"] is base,"inconsistent original floor")
    failures = []
    if not base:
        failures.append("base_census")
    if capacity["capable"]<full:
        failures.append("independent_feedback_groups")
    if not power:
        failures.append("joint_sensitivity")
    return dict(census_eligible=base, minimum_census_journals=floor,
                minimum_with_feedback=full, available=capacity["capable"],
                missing_for_feedback=max(0,full-capacity["capable"]),
                reference_simulation_pass=power, failures=failures)


def audit():
    blob = raw("search.jsonl")+raw("retrieval.jsonl")
    require(sha256(blob).hexdigest()==LOG, "receipt archive changed")
    retrieval = check_log(blob)
    require(sha256(raw("inventory.json")).hexdigest()==CENSUS,"census report changed")
    ids = json.loads(raw("identifiers.json"))
    v = json.loads(raw("inventory.json"))
    require(v["identifiers"]==sha256(raw("identifiers.json")).hexdigest(), "identifier report")
    require(ids["plan"]==sha256(raw("SAMPLING.md")).hexdigest(),"changed sampling")
    years = {str(y) for y in range(1990,2008)}
    require(years==set(ids["year"])==set(v["years"]),"missing year")
    totals = Counter()
    missing = pages = 0
    for y in sorted(years):
        initial,final = ids["year"][y],v["years"][y]
        annual = initial["annual"]
        flow = Counter(final["exclusions"])
        require(flow.total()==annual and flow["prior_id"]==initial["prior"]
                and flow["shared_id"]==initial["repeated"]
                and initial["possible"]==annual-initial["prior"]-initial["repeated"], "annual flow")
        missing += final["missing_doi"]
        pages += (annual+179)//180
        totals.update(flow)
    require(pages==v["receipts"]["success"] and retrieval["success"]==pages+18*13,
            "request count mismatch")
    require(Counter(x["error"] for x in retrieval["failed"])==v["receipts"]["failed"],
            "failure accounting")
    require(totals.total()==ids["annual"] and totals["included"]==v["papers"]
            and v["papers"]==sum(row["papers"] for row in v["eras"].values()),
            "population count mismatch")
    require(sum(v["journal_period_masks"].values())==v["capacity"]["capable"],"era overlap")
    power = json.loads(raw("power_verified.json"))
    reference, = (r for r in power["scenarios"] if r["scenario"]["key"]=="reference")
    result = reference["detection"]["0.10"]["joint"]
    ready = result["events"] >= .80*result["trials"]
    require(ready==power["reference_passes"] and result["trials"]==20_000,"simulation gate")
    design = screen(v["capacity"],ready)
    require(design["failures"],"Passing these checks would still require a separate review")
    return dict(status="closed_without_outcome_access", model_requests=0, known_model_tokens=0,
                design=design, flow=totals, missing_raw_doi=missing, receipts=retrieval,
                input_pages=pages, log_sha256=LOG, inventory_sha256=CENSUS)


if __name__=="__main__":
    print(json.dumps(audit(), indent=2, sort_keys=True))
