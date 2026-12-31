"""Balanced journal allocation with a larger teaching pool and disjoint sensitivity set."""
from collections import Counter
from fractions import Fraction

from archive_client import need, order
from prior_pool import previous

TRAIN = {"fit": 15, "first": 384, "second": 384}
HOLD = ("keyword", "title")
ROLES = (*TRAIN, *HOLD)


def assign(groups, older):
    totals, number, skipped = Counter(), Counter(), Counter()
    result = []
    queue = sorted(groups, key=lambda name: (name not in older, -len(groups[name]), order("assignment", name)))
    for name in queue:
        pairs = groups[name]
        need(1 <= len(pairs) <= 6)
        vacant = [k for k in TRAIN if totals[k] < TRAIN[k]]
        if vacant:
            role = min(vacant, key=lambda k: Fraction(totals[k], TRAIN[k]))
            keep = min(2, TRAIN[role] - totals[role], len(pairs))
            skipped["unused_teaching"] += len(pairs) - keep
        elif name in older:
            skipped["earlier"] += len(pairs)
            continue
        else:
            role = min(HOLD, key=lambda k: (totals[k], number[k]))
            keep = len(pairs)
        need(keep > 0)
        for x, y in pairs[:keep]:
            result.append(dict(group=name, role=role, support=x, target=y, order=order("pair", x, y)))
        totals[role] += keep
        number[role] += 1
    need(len(result) + sum(skipped.values()) == sum(map(len, groups.values())))
    result.sort(key=lambda row: (ROLES.index(row["role"]), row["order"]))
    return result, dict(unused_teaching=skipped["unused_teaching"], prior_journal_pairs=skipped["earlier"])


def assess(roster, records, authors, older):
    used, teaching, by_group = set(), set(), {}
    for row in roster:
        role, journal = row["role"], row["group"]
        need(role in ROLES and by_group.setdefault(journal, role) == role)
        need(role in TRAIN or journal not in older)
        for side in ("support", "target"):
            key = row[side]
            need(key not in used and records[key]["people"] and records[key]["reason"] == "eligible")
            used.add(key)
            if role in TRAIN:
                teaching.update(records[key]["people"])
    aliases = [k for tag in used for k in records[tag]["keys"]]
    need(len(aliases) == len(set(aliases)) and len(used) == 2 * len(roster))
    result, summary, errors = [], {}, []
    past = set(authors)
    for role in ROLES:
        all_pairs, retained, matches = Counter(), Counter(), Counter()
        for entry in roster:
            if entry["role"] != role:
                continue
            journal = entry["group"]
            all_pairs[journal] += 1
            left, right = (set(records[entry[k]]["people"]) for k in ("support", "target"))
            overall = left | right
            prior = not past.isdisjoint(overall)
            local = role in HOLD and not teaching.isdisjoint(overall)
            omit = role in HOLD and (prior or local)
            matches["prior"] += int(prior)
            matches["teaching"] += int(local)
            matches["shared"] += int(not left.isdisjoint(right))
            if not omit:
                retained[journal] += 1
            result.append(dict(entry, omit=omit))
        n, m = sum(all_pairs.values()), len(all_pairs)
        k, g = sum(retained.values()), len(retained)
        need(max(all_pairs.values(), default=0) <= (2 if role in TRAIN else 6))
        if role in TRAIN:
            if n != TRAIN[role] or m * 2 < TRAIN[role]:
                errors.append(role + "_teaching")
        else:
            if n < 48 or m < 24:
                errors.append(role + "_primary")
            if k < 24 or g < 12:
                errors.append(role + "_sensitivity")
        summary[role] = dict(pairs=n, journals=m, retained=k, retained_journals=g,
                             shared_pair=matches["shared"], prior_authors=matches["prior"],
                             learning_authors=matches["teaching"])
    need(len(result) == len(roster))
    return result, dict(roles=summary, pairs=len(roster), journals=len(by_group), unmet=errors,
                        capacity=not errors)


def allocate(rows, prior):
    records = {r["key"]: r for r in rows}
    need(len(records) == len(rows))
    groups, restricted, counts = previous.groups.pairing(rows, prior["venues"])
    roster, skipped = assign(groups, restricted)
    result, summary = assess(roster, records, prior["people"], restricted)
    need(counts["eligible"] == counts["capped"] + counts["unpaired"] + 2 * (len(result) + sum(skipped.values())))
    return result, dict(pairing=counts, discarded=skipped, **summary)
