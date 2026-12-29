"""Freeze paths, approval substitutions and a pre-outcome audit of authority."""

from collections import Counter
from dataclasses import astuple

from eval_inputs import ARMS, BLOCKS, scope_check
from eval_decisions import DIRECT, GATES, Context, choices, interventions, per_journal, table
import scale_governance as gov
import succession as paths
from transport import need
import trial

SWAPS = (3, 4)


def card(ctx, j, picks):
    qs = ctx.questions["primary"][j]
    record = trial.values(qs, picks, ctx.view[j][2])
    if ctx.extra is None:
        return record
    chosen = trial.chosen(qs, picks)
    additional = tuple(
        trial.mean([ctx.extra[j][a] for a in chosen[k : k + 6]]) for k in range(0, 24, 6)
    )
    return (*record, additional)


def same_prefix(j, offers, cards, donor, mode, path):
    """Require complete numerical equality against the earlier four-turn engine."""
    local = tuple(row[:4] for row in cards[:5])
    other = tuple(row[:4] for row in donor[:5]) if mode == "other" else None
    if mode == "suppressed":
        prior = gov.path(j, offers[:4], local, mode).decisions
    else:
        prior = paths.govern(j, offers[:4], local, mode, other)
    need(prior == path.decisions[:4])


def local_probes(j, offers, cards, native, versions):
    """Evaluate the G2 and G3 judge at the same native G3 and G4 opportunities."""
    stack = trial.Lineage.start(trial.INITIAL)
    probes = []
    for t in range(1, 5):
        offer = offers[t - 1]
        q = paths.evidence(j, stack, offer, cards, "active")
        actual = stack.consider(offer, q)
        reference = native.decisions[t - 1]
        need(gov.review(stack, actual) == reference)
        if t in SWAPS:
            pair = [gov.review(stack, gov.option(stack, offer, q, versions[g])) for g in (2, 3)]
            need(all(v.available == reference.available for v in pair))
            if versions[2].trees[4] == versions[3].trees[4]:
                need(pair[0] == pair[1])
            if reference.actor in (2, 3):
                need(pair[reference.actor - 2] == reference)
            probes.append([astuple(r) for r in pair])
        stack = actual[0]
    return probes


def formatted(item):
    return dict(
        native=astuple(item["native"]),
        forced={k: [astuple(x) for x in seq] for k, seq in item["forced"].items()},
        controls={k: astuple(v) for k, v in item["controls"].items()},
    )


def trajectory(unit, source, offers, cards, donor, versions, judges):
    snapshots = {}
    for mode in gov.PATHS:
        path = gov.path(unit, offers, donor if mode == "other" else cards, mode)
        same_prefix(unit, offers, cards, donor, mode, path)
        snapshots[mode] = path
    native = snapshots["active"]
    swaps = local_probes(unit, offers, cards, native, versions)
    last = None
    counts = None
    if len(offers) == 5:
        last = {}
        for mode in gov.MODES:
            result = gov.fifth(unit, offers, cards, donor, native, judges, source, mode)
            if mode == "fresh":
                counts = gov.authority(result, source)
            last[mode] = formatted(result)
    return (
        dict(
            paths={k: [astuple(v) for v in p.decisions] for k, p in snapshots.items()},
            pair23=swaps,
            fifth=last,
        ),
        counts,
    )


def decisions(ctx, source, writer, versions, judges):
    submitted = writer.offers
    scope_check(len(submitted))
    need(versions == paths.drafts(submitted))
    ratings = [table(ctx, p, (*DIRECT, *GATES)) for p in versions]
    cards = {j: tuple(card(ctx, j, v["adapted"].picks[j]) for v in ratings) for j in ctx.targets}
    mapping = trial.cycle(ctx.targets)
    resets, hybrids, dropped, logs = interventions(ctx, writer, versions)
    records, proofs, authority = {}, {}, {}
    for j in ctx.targets:
        path, audit = trajectory(
            j, source, submitted, cards[j], cards[mapping[j]], versions, judges
        )
        if audit is not None:
            authority[j] = audit
        records[j] = dict(
            choices={key: [choices(t[key].picks[j]) for t in ratings] for key in ratings[0]},
            **per_journal(j, resets, hybrids, dropped),
            **path,
        )
        proofs[j] = {k: [t[k].scores[j] for t in ratings] for k in ("adapted", "approval")}
    return records, proofs, logs, authority


def totals(audits):
    summed = Counter()
    for item in audits:
        summed["assigned"] += 1
        for k in ("exposed", "legal", "restore", "bound"):
            summed[k] += item[k]
        for name, value in item["differs"].items():
            summed["changes_" + name] += value
        summed["exposed_legal"] += item["exposed"] * item["legal"]
        summed["exposed_restore"] += item["exposed"] * item["restore"]
    need(summed["bound"] <= summed["exposed_legal"] <= summed["exposed"] <= summed["assigned"])
    return dict(summed)


def summarize_audit(counts, scope, targets):
    scope_check(scope)
    if scope == 4:
        need(not any(counts.values()))
        return None
    out = {}
    for arm in ARMS:
        rows = []
        for b in BLOCKS:
            block = counts[b, arm]
            need(set(block) == set(targets))
            rows.append(totals(block.values()))
        overall = totals(counts[b, arm][j] for b in BLOCKS for j in targets)
        need(overall["assigned"] == 8 * len(targets))
        need(all(overall[k] == sum(row[k] for row in rows) for k in overall))
        out[arm] = dict(
            by_block=rows, overall=overall, absolute_bound=[overall["bound"], overall["assigned"]]
        )
    return out


def generate(evidence, authors, progress=None):
    """Stream one file at a time to bound memory and keep replay byte comparable."""
    scope = 4 + int(evidence.extra is not None)
    need(set(authors) == {(b, a) for b in BLOCKS for a in ARMS})
    need(all(len(v.offers) == scope for v in authors.values()))
    ctx = Context(evidence)
    yield "menus.jsonl", [ctx.comparisons(j) for j in ctx.targets]
    counts, omissions = {}, []
    for b in BLOCKS:
        versions = {a: paths.drafts(authors[b, a].offers) for a in ARMS}
        judges = {a: versions[a][3:5] for a in ARMS}
        records, proofs = {}, {}
        for a in ARMS:
            data, scores, log, audit = decisions(ctx, a, authors[b, a], versions[a], judges)
            records[a] = data
            proofs[a] = scores
            counts[b, a] = audit
            omissions.append(dict(block=b, arm=a, drops=log))
            if progress:
                progress(b, a)
        for key, items in (("choices", records), ("ratings", proofs)):
            yield (
                f"{key}_{b}.jsonl",
                [dict(unit=j, block=b, arms={a: items[a][j] for a in ARMS}) for j in ctx.targets],
            )
    ctx.clear()
    yield "omissions.json", omissions
    yield (
        "authority.json",
        dict(
            scope=scope,
            blocks=len(BLOCKS),
            components=len(ctx.targets),
            fifth=summarize_audit(counts, scope, ctx.targets),
        ),
    )
