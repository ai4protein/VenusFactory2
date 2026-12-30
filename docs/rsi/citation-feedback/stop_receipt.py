"""Count all authoring attempts after the accounting stop. No service or late keys."""

from collections import Counter
from datetime import datetime
import sys

from open_keys import OUTPUT
from transport import HERE, digest, lines, need, pack, write
import write_rules as writers

REPORT = HERE / "delivery_stop.json"


def boundary():
    paths = ["readout.lock", "mask_test.json", "terminal.lock", "actions.lock", "results.lock"]
    paths += ["common_actions.json", "estimates.json"]
    need(not any(p.exists() or p.is_symlink() for p in [*OUTPUT[1:], *(HERE / n for n in paths)]))
    need(not any(HERE.glob("actions_*_*.json")) and not any(HERE.glob("score_*_*.json")))


def measured(rows):
    have = [r for r in rows if r["usage"]["total_tokens"] is not None]
    fields = writers.adapter.COUNTS
    for row in have:
        need(all(isinstance(row["usage"][k], int) for k in fields))
    for row in rows:
        if row["usage"]["total_tokens"] is None:
            need(all(row["usage"][k] is None for k in fields))
    values = sorted(round(r["seconds"] * 1_000_000) for r in have)
    n = len(values)
    need(n > 0)
    return dict(
        requests=len(rows),
        complete=n,
        missing=len(rows) - n,
        known_cost=sum(r["cost_usd"] is not None for r in rows),
        provenance=Counter(r["total_source"] for r in rows),
        reported_versions=Counter(r["version"] for r in rows),
        available_only={k: sum(r["usage"][k] for r in have) for k in fields},
        completed_microseconds=[values[0], (values[(n - 1) // 2] + values[n // 2]) // 2, values[-1]],
    )


def audit():
    boundary()
    record = writers.verify()
    need(record["accounting"]["advance"] is False)
    rows = lines(HERE / writers.FILES[0])
    events = lines(HERE / writers.FILES[1])
    bad = [r for r in rows if r["status"] != "valid"]
    need(len(bad) == 1 and bad[0]["case"] == "citation-7-reassigned-4")
    need(bad[0]["issues"] == ["missing_completion", "timeout"] and bad[0]["seconds"] >= 720)
    need(all(r["total_source"] == ("unknown" if r in bad else "summed") for r in rows))
    need(record["accounting"]["account"]["all"]["tokens"]["total_tokens"] is None)
    need(len(events) == 192 and len(rows) == 96)
    seconds = (datetime.fromisoformat(events[-1]["utc"]) - datetime.fromisoformat(events[0]["utc"]))
    groups = {a: measured([r for r in rows if f"-{a}-" in r["case"]]) for a in writers.ARMS}
    groups["all"] = measured(rows)
    need(groups["all"]["complete"] == 95)
    boundary()
    return dict(
        advance=False,
        archive=digest((HERE / writers.ARCHIVE).read_bytes()),
        failed_at=bad[0]["case"],
        failure_microseconds=round(1e6 * bad[0]["seconds"]),
        spans_microseconds=round(1e6 * seconds.total_seconds()),
        arms=groups,
    )


if __name__ == "__main__":
    need(sys.argv[1:] in (["--record"], ["--check"]))
    result = audit()
    if sys.argv[1:] == ["--record"]:
        write(REPORT, result)
    need(REPORT.read_bytes() == pack(result))
    print("Closed", digest(pack(result)), "measured only", result["arms"]["all"]["available_only"])
