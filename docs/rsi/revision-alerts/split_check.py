"""Independent reconstruction of list membership and time availability."""
from collections import defaultdict
from datetime import date
from hashlib import sha256
import json

from source import SUBJECTS, require


def reorder(role, keys):
    def priority(k):
        payload = json.dumps(["alert36", role, k], separators=(",", ":"))
        return sha256(payload.encode()).hexdigest(), k
    return sorted(keys, key=priority)


def verify(values, arrangement, report):
    raw = {k: (row.field, row.day, row.topic, row.abstract) for k, row in values.items()}
    used = set()
    development, transfer = SUBJECTS
    year = lambda k: raw[k][1].year
    mo = lambda k: raw[k][1].month
    source = {k for k in raw if raw[k][0] == development}
    early = reorder("fit", [k for k in source if year(k) == 2020 and mo(k) <= 6])
    remain = (len(early)+2)//3
    midpoint = len(early)-remain
    train, library = early[:midpoint], early[midpoint:]
    require(arrangement["fit"] == train and arrangement["bank"] == library)
    require(report["fit"] == midpoint and report["bank"] == remain)
    used.update(early)
    failures = []
    if len(train) < 60:
        failures.append("fitting sample")
    if len(library) < 30:
        failures.append("teaching library")

    def order_class(k):
        _, _, hit, length = raw[k]
        return hit, 0 if length < 125 else 2 if length >= 200 else 1

    def prior(group, pool, teaching):
        pos = sorted(map(order_class, group))[(len(group)-1)//2]
        limit = raw[group[0]][1].replace(day=1).toordinal()-180
        earlier = [i for i in pool if raw[i][1].toordinal() < limit]
        if teaching:
            ranks = reorder("teach/"+group[0], earlier)
        else:
            ranks = reorder("support", earlier)
            ranks.sort(key=lambda k: raw[k][1], reverse=True)
        ranks.sort(key=lambda k: abs(order_class(k)[1]-pos[1]))
        ranks.sort(key=lambda k: order_class(k)[0] != pos[0])
        best = {}
        for record in ranks:
            day = raw[record][1]
            if day not in best:
                best[day] = record
        return sorted(list(best.values())[:4], key=lambda k: raw[k][1])

    require(len(arrangement["waves"]) == 4)
    for i, tasks in enumerate(arrangement["waves"]):
        members = [k for k in source if year(k) == 2021 and 3*i < mo(k) <= 3*(i+1)]
        expected = reorder("wave", members)[:64]
        require([k for k, _ in tasks] == expected and report["teaching"][i] == len(expected))
        require(all(prior([k], library, True) == support for k, support in tasks))
        if len(tasks) < 40:
            failures.append(f"teaching wave {i+1}")
        if any(len(support) < 4 for _, support in tasks):
            failures.append(f"teaching days {i+1}")
        used.update(expected)
    for field in (development, transfer):
        bins = defaultdict(list)
        pool = set()
        for k, (category, day, _, _) in raw.items():
            if field != category:
                continue
            if day >= date(2022, 7, 1):
                bins[day.strftime("%Y-%m")].append(k)
            elif date(2020, 7, 1) <= day < date(2021, 1, 1) or day >= date(2022, 1, 1):
                pool.add(k)
        expected = []
        months = {}
        for stamp in sorted(bins):
            keys = reorder("holdout", bins[stamp])
            n = min(len(keys) >> 1, 16)
            pool.update(keys[n:])
            if n:
                months[stamp] = n
            targets = sorted(reorder("bundle", keys[:n]), key=order_class)
            for i in range(0, n, 4):
                window = targets[i:i+4]
                support = prior(window, pool, False)
                require(not used.intersection(window+support))
                pool.difference_update(support)
                used.update(window+support)
                expected.append([window, support])
        require([list(x) for x in arrangement["fields"][field]] == expected)
        stats = report["evaluation"][field]
        require(stats["targets"] == sum(months.values()) and stats["months"] == months)
        require(stats["groups"] == len(expected) and stats["remaining"] == len(pool))
        require(stats["observations"] == sum(len(obs) for _, obs in expected))
        bad = sum(len(obs) < 4 for _, obs in expected)
        require(stats["unfilled"] == bad)
        if sum(months.values()) < 230:
            failures.append(field+" targets")
        if len(months) < 24:
            failures.append(field+" months")
        if len(expected) < 60:
            failures.append(field+" groups")
        if bad:
            failures.append(field+" support")
    require(report["failures"] == failures and report["sufficient"] is (not failures))
    require(report["used"] == len(used) and report["unused"] == len(raw)-len(used))
