"""Deterministic chronology and nonidentifying sampling keys. Does not read ratings."""
from collections import Counter
from datetime import date

import editions as e
from editions import SOURCE, document, key, need, private, sha
import date_capacity
import support_days


def phase(calendar):
    data = support_days.diagnose(calendar)
    expected = document(SOURCE / "capacity.json")
    timing = document(SOURCE / "timing.json", expected["base"])
    need(data == expected["counts"] and data["capacity"])
    need(e.pack(date_capacity.plan(list(calendar.values()))) == e.pack(timing["stats"]))
    need(document(SOURCE / "overlap.json", timing["screen"])["base"] == timing["assessed"])
    need(document(SOURCE / "pairs.json", timing["assessed"])["broad"]["eligible"] == 884)
    return data


def calendar():
    cap = document(SOURCE / "capacity.json")
    entries = document(private() / "chronology.local", cap["calendar"])
    need(len(entries) == 650)
    order = [i for i, _, _ in entries]
    need(order == sorted(set(order)) and all(e.integer(i, 0, 3885) for i in order))
    dates = {j: (date.fromordinal(d1), date.fromordinal(d2)) for j, d1, d2 in entries}
    phase(dates)
    return dates


def opaque(i):
    need(e.integer(i, 0, 3885))
    return key("ordinal", i)


def assign(dates):
    building, available, future = support_days.partition(dates)
    need(tuple(map(len, building)) == e.SIZES)
    need(len(available) == 131 and len(future) == 239)
    roles = dict(zip(e.QUEUE, building, strict=True))
    roles["pending"] = available
    ready, unable = [], []
    for i in future:
        days = {dates[j][1] for j in available if dates[j][1] < dates[i][0]}
        (ready if len(days) >= 4 else unable).append(i)
    need(len(ready) == 230 and len(unable) == 9)
    roles.update(test=ready, unavailable=unable)
    hidden = {i: opaque(i) for i in dates}
    need(len(set(hidden.values())) == len(hidden))
    return {k: sorted(v, key=hidden.get) for k, v in roles.items()}


def verify_allocation(rows, roles):
    """Second reconstruction by ordered completed and started days."""
    ordered = sorted(rows, key=lambda i: (rows[i][1], i))
    boundaries = [rows[ordered[r-1]][1] for r in (80,120,160,200,240,280)]
    need(len(set(boundaries)) == 6)
    decisions = {i:k for k,group in roles.items() for i in group}
    need(Counter(i for group in roles.values() for i in group) == Counter(rows.keys()))
    for i in rows:
        start, end = rows[i]
        check = next((s for s,cut in zip(e.QUEUE,boundaries,strict=True) if end<=cut), None)
        if check is None and start <= boundaries[-1]:
            check = "pending"
        if check is None:
            dates = {b for a,b in rows.values() if a <= boundaries[-1] < b < start}
            check = "test" if len(dates) >= 4 else "unavailable"
        need(decisions[i] == check)
    need(len({rows[k][0] for k in roles["test"]}) == 165)
    need(len({rows[k][0].strftime("%Y-%m") for k in roles["test"]}) == 22)


def allocation():
    dates = calendar()
    roles = assign(dates)
    verify_allocation(dates,roles)
    return dates, roles


def seal(dates, roles):
    # The ordered indices and exact dates stay private.
    groups = {k: sha(e.pack(ids)) for k, ids in roles.items()}
    return dict(calendar=document(SOURCE/"capacity.json")["calendar"], groups=groups,
                roles={k: len(v) for k,v in roles.items()})
