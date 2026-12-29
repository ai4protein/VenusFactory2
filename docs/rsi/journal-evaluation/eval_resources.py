"""Cost distributions for all attempted calls, retaining partial and absent usage."""

from collections import Counter, defaultdict
from decimal import Decimal
from math import isfinite

from eval_inputs import ARMS, BLOCKS, scope_check, study
from transport import need


def quantitative(counter):
    need(counter and all(x is None or type(x) is int and x >= 0 for x in counter))
    clean = sorted(x for x in counter if x is not None)
    n = len(clean)
    half = None if not n else [clean[(n - 1) // 2] + clean[n // 2], 2]
    return dict(
        observed=n,
        missing=len(counter) - n,
        measured_only=sum(clean) if n else None,
        total=sum(clean) if n == len(counter) else None,
        median=half,
        minimum=clean[0] if n else None,
        maximum=clean[-1] if n else None,
    )


def budget(rows):
    need(
        rows
        and all(
            r["requested"] == study.delivery.RUNTIME
            and r["effort"] == study.delivery.EFFORT
            and r["deadline"] == study.delivery.LIMIT
            for r in rows
        )
    )
    need(all(isfinite(r["seconds"]) and r["seconds"] >= 0 for r in rows))
    costs = [r["cost_usd"] for r in rows if r["cost_usd"] is not None]
    amount = str(sum(Decimal(str(x)) for x in costs)) if costs else None
    return dict(
        slots=len(rows),
        statuses=dict(Counter(r["status"] for r in rows)),
        issues=dict(Counter(tag for r in rows for tag in r["issues"])),
        client=dict(Counter(r["version"] for r in rows)),
        model_confirmations=sum(r["observed_model"] for r in rows),
        effort_confirmations=sum(r["observed_effort"] for r in rows),
        sources=dict(Counter(r["total_source"] for r in rows)),
        reconnects=sum(r["reconnections"] for r in rows),
        usage={k: quantitative([r["usage"][k] for r in rows]) for k in study.delivery.COUNTS},
        request_microseconds=quantitative([round(r["seconds"] * 1_000_000) for r in rows]),
        cost_usd=dict(
            measured_only=amount,
            reported=len(costs),
            total=amount if len(costs) == len(rows) else None,
        ),
    )


def report(cohorts, scope):
    scope_check(scope)
    groups = defaultdict(list)
    cases = []
    ledger = set()
    for phase in (study.FIRST, study.NEXT):
        for slot, row in zip(
            (s for batch in study.design.schedule(phase) for s in batch),
            cohorts[phase],
            strict=True,
        ):
            b, a, g = slot
            need(b in BLOCKS and a in ARMS and row["case"] == study.design.case(phase, b, a, g))
            need(row["receipt_digest"] not in ledger)
            ledger.add(row["receipt_digest"])
            groups["all"].append(row)
            groups[phase].append(row)
            groups["wave_" + str(g)].append(row)
            groups["wave_" + str(g) + "/" + a].append(row)
            groups["history/" + a].append(row)
            groups["status/" + row["status"]].append(row)
            if g <= scope:
                groups["analyzed"].append(row)
            if row["status"] != "valid":
                cases.append(
                    {
                        k: row[k]
                        for k in (
                            "case",
                            "status",
                            "issues",
                            "receipt_digest",
                            "usage",
                            "total_source",
                        )
                    }
                )
    need(len(ledger) == 120 and len(groups["analyzed"]) == scope * 24)
    return dict(
        requested=study.delivery.RUNTIME,
        requested_effort=study.delivery.EFFORT,
        limit_seconds=study.delivery.LIMIT,
        scope=scope,
        failed=cases,
        groups={k: budget(rows) for k, rows in groups.items()},
    )
