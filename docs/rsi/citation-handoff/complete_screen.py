"""Apply the original identity rules with a mask for whole unavailable calendar years."""

from collections import Counter
import json
import sys

import handoff_years as years
import handoff_screen as criteria
import history_guard as history
from handoff_population import ROOT, PRIVATE
from legacy import offline
from transport import digest, need, pack, write

BINDING = ROOT / "years_screen.lock"
SUMMARY = ROOT / "years_screen.json"
POOL = PRIVATE / "years_eligible.json"
METHOD = ("complete_screen.py", "test_complete_screen.py", "YEARS.md", "PAIRING.md", "TRANSFER.md")


def files():
    paths = [years.REPORT, years.LOCK, years.EVENTS, criteria.BINDING, *years.BASE]
    if years.PAGES.exists():
        paths.append(years.PAGES)
    return paths


def binding():
    data = files() + [ROOT / f for f in METHOD]
    need(all(p.is_file() and not p.is_symlink() for p in data))
    return dict(
        criteria=criteria.seal(),
        acquisition=years.seal(),
        files={p.name: digest(p.read_bytes()) for p in data},
    )


def seal():
    payload = pack(binding())
    need(payload == BINDING.read_bytes() and not BINDING.is_symlink())
    return digest(payload)


def load():
    summary = json.loads(SUMMARY.read_bytes())
    need(summary["protocol"] == seal())
    need(POOL.is_file() and not POOL.is_symlink())
    raw = POOL.read_bytes()
    need(digest(raw) == summary["projection"])
    pool = json.loads(raw)
    need(len(pool) == summary["volume"]["papers"])
    for row in pool:
        need(row["calendar"] is False and row["withheld"] is False)
        need(row["date"][:4] in summary["years_eligible"])
    return pool


def classify(rows, periods):
    closed = sorted(k for k, v in periods.items() if not v["complete"])
    open_years = sorted(set(periods) - set(closed))
    need(closed in (["2023"], ["2023", "2024"]))
    need(all(periods[k]["annual"] == periods[k]["covered"] for k in open_years))
    need(len(rows) == sum(v["covered"] for v in periods.values()))
    states = Counter()
    for row in rows:
        need(type(row["calendar"]) is bool and type(row["withheld"]) is bool)
        if row["calendar"]:
            need(row["withheld"])
            states["incomplete_calendar"] += 1
        elif row["withheld"]:
            states["date_in_complete_calendar"] += 1
        else:
            need(row["date"][:4] in open_years)
            states["subject_to_identity_screen"] += 1
    need(states["incomplete_calendar"] == sum(periods[y]["covered"] for y in closed))
    return open_years, states


def run(save):
    sys.addaudithook(offline)
    if save:
        need(not SUMMARY.exists() and not POOL.exists())
    code = seal()
    current = years.check(False)
    periods = json.loads(years.REPORT.read_bytes())["years"]
    valid, masks = classify(current, periods)
    print("calendar mask", masks, flush=True)
    old = history.rebuild()
    restricted = criteria.screen.index(current)
    pool, facts = criteria.admit(old, current, restricted)
    need(facts["steps"]["withheld"] == len(current) - masks["subject_to_identity_screen"])
    facts.update(
        protocol=code,
        years_eligible=valid,
        calendar_counts=masks,
        history=old.audit,
        calendar=digest(years.REPORT.read_bytes()),
    )
    need(seal() == code)
    if save:
        write(POOL, pool)
        write(SUMMARY, facts)
    need(SUMMARY.read_bytes() == pack(facts) and load() == pool)
    print("old identity counts", old.audit["counts"])
    for item in ("steps", "volume", "metadata_only", "new"):
        print(item, facts[item])


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--freeze"]:
        need(not any(p.exists() for p in (BINDING, SUMMARY, POOL)))
        years.check(True)
        write(BINDING, binding())
        print("eligibility digest", seal())
    elif args in (["--build"], ["--check"]):
        run(args == ["--build"])
    else:
        raise SystemExit("Use --freeze, --build or --check")
