"""Public audit of article slots, retries, journal assignment and evidence availability."""

from collections import Counter
import json
import re

from access_xml import inspect
from format_pilot import analyze as check_pilot, OUT as PILOT
from open_data import analyze as check_cloud, OUT as CLOUD
from pairs import WIDTH, SLOTS
from series import LOCK, OUTPUTS, LOGS, PHASES, fingerprints
from transport import digest, lines, need, pack


def layout(spec):
    groups = spec["plan"]["groups"]
    need(spec["plan"]["excluded"] == 64)
    need([g for g, _, _ in groups] == list(range(len(groups))))
    need(all(p in (0, 1) and 2 <= len(v) <= WIDTH for _, p, v in groups))
    ids = [i for _, _, v in groups for i in v]
    need(ids == list(range(len(ids))))
    need(re.fullmatch("[0-9a-f]{64}", spec["plan"]["binding"]))
    return groups


def valid_phase(spec, phase, summary, log):
    tasks = {j: v for j, p, v in layout(spec) if p == phase}
    need(summary["planned"] == len(tasks) and summary["phase"] == phase)
    records, _, _, _ = inspect(log)
    need(summary["events"] == Counter(e["event"] for e in log))
    need(summary["ledger"] == digest(b"".join(map(pack, log))))
    need(summary["lock"] == digest(pack(spec)))
    selected = summary["membership"]
    need(len({r["group"] for r in selected}) == len(selected))
    need(all(r["phase"] == phase and r["group"] in tasks for r in selected))
    used = set()
    accepted = {}
    for stage in selected:
        ids = tasks[stage["group"]]
        need(len(stage["publishers"]) == len(stage["papers"]) == 2)
        need(all(p is None or type(p) is int and p >= 0 for p in stage["publishers"]))
        for pos, contexts in stage["papers"]:
            need(pos not in used and pos in ids and records[pos].get("reason") == "saved")
            need(len(contexts) == len(set(contexts)) == SLOTS)
            need(all(type(k) is int and 0 <= k < records[pos]["contexts"] for k in contexts))
            used.add(pos)
        accepted[stage["group"]] = max(ids.index(pos) for pos, _ in stage["papers"])
    ordered = []
    need(len(summary["rounds"]) == WIDTH)
    counts = [0] * WIDTH
    for j, v in tasks.items():
        limit = accepted.get(j, len(v) - 1)
        ordered.extend(v[: limit + 1])
        for k in range(limit + 1):
            counts[k] += 1
    need(set(ordered) == set(records) and len(ordered) == len(records))
    for k, (n, paired) in enumerate(summary["rounds"]):
        need(n == counts[k] and paired == list(accepted.values()).count(k))
    need(len(accepted) == summary["pairs"].get("selected", 0))
    need(2 * len(accepted) == sum(summary["used_by_year"].values()))
    need(
        all(
            (2018 <= int(y) <= 2021 if phase == 0 else 2022 <= int(y) <= 2024)
            for y in summary["used_by_year"]
        )
    )
    need(len(records) == sum(summary["articles"].values()))
    categories = Counter()
    signatures = set()
    for event in records.values():
        category = event.get("reason", "transport")
        if category == "saved":
            for f in ("projection", "seal"):
                need(re.fullmatch("[0-9a-f]{64}", event[f]) and event[f] not in signatures)
                signatures.add(event[f])
            need(1 <= event["contexts"] <= event["candidates"] <= 200 and event["candidates"] >= 12)
            category = "ready" if event["contexts"] >= SLOTS else "few_contexts"
        categories[category] += 1
    counted = Counter(summary["articles"])
    n = sum(counted.pop(k, 0) for k in ("author", "prior_serial", "candidate"))
    counted["ready"] = n
    need(categories == counted)
    return len(records), len(accepted), {event["request"] for event in records.values()}


def audit(count=2):
    spec = json.loads(LOCK.read_bytes())
    need(pack(spec) == LOCK.read_bytes() and fingerprints() == spec["code"])
    need(pack(check_pilot()) == PILOT.read_bytes() and pack(check_cloud()) == CLOUD.read_bytes())
    touched = set()
    for phase in range(count):
        info = json.loads(OUTPUTS[phase].read_bytes())
        need(pack(info) == OUTPUTS[phase].read_bytes())
        n, k, marks = valid_phase(spec, phase, info, lines(LOGS[phase]))
        need(touched.isdisjoint(marks))
        touched.update(marks)
        print(PHASES[phase], n, "requested", k, "journal pairs", 2 * SLOTS * k, "masked contexts")


if __name__ == "__main__":
    audit()
