"""Per-block descriptive audit and aggregation. No selection on observed performance."""

from collections import Counter, defaultdict

from eval_inputs import ARMS, BLOCKS
from eval_scores import DEN
from eval_errors import Taxonomy
from eval_mechanisms import Claims, changes, ablation, isolation, two_to_three, transfer
import retrieval
import succession
from transport import need


class Panel:
    def __init__(self, targets):
        self.targets = targets
        self.blocks = defaultdict(Counter)
        self.journals = defaultdict(Counter)
        self.registered = None
        self.seen = set()

    def add(self, b, j, row):
        need((b, j) not in self.seen and b in BLOCKS and j in self.targets)
        self.seen.add((b, j))
        if self.registered is None:
            self.registered = sorted(row)
        need(sorted(row) == self.registered and all(type(x) is int for x in row.values()))
        self.blocks[b].update(row)
        self.journals[j].update(row)

    def totals(self):
        n = len(self.targets)
        need(len(self.seen) == 8 * n)
        report = {}
        for name in self.registered:
            blocks = [self.blocks[b][name] for b in BLOCKS]
            journals = [self.journals[j][name] for j in self.targets]
            val = sum(blocks)
            need(val == sum(journals))
            # All entries are on the common summed scale. Some derived sums
            # additionally need a factor 2 or 3 as listed in the protocol.
            scale = (
                2
                if "_twice_" in name or name.endswith("_sum_others")
                else 3
                if name.endswith("_sum_all")
                else 1
            )
            report[name] = dict(
                numerator=val,
                denominator=scale * DEN * 8 * n,
                by_block=blocks,
                positive_blocks=sum(v > 0 for v in blocks),
                zero_blocks=blocks.count(0),
                positive_units=sum(v > 0 for v in journals),
                zero_units=journals.count(0),
                min_without_unit=val - max(journals),
                max_without_unit=val - min(journals),
            )
        return report


def fixed_methods(books, targets):
    need(set(books) == set(targets))
    results = {}
    for name in retrieval.SCORES:
        values = {
            key: sum(books[j].singles[name][m] for j in targets)
            for m, key in enumerate(retrieval.NAMES)
        }
        high = max(values.values())
        results[name] = dict(
            numerators=values, hindsight=[k for k, v in values.items() if v == high]
        )
    selectors = {
        k: sum(books[j].references[k] for j in targets) for k in books[targets[0]].references
    }
    return dict(primary_selectors=selectors, methods=results, denominator=DEN * len(targets))


def omissions(log, targets):
    need(len(log) == 24)
    ledger = {}
    for row in log:
        key = row["block"], row["arm"]
        need(key not in ledger and key[0] in BLOCKS and key[1] in ARMS)
        result = {}
        for label, steps in row["drops"].items():
            need(len(steps) == 4)
            summaries = []
            for target, match in steps:
                need(len(target) == len(set(target)) == len(match) == len(set(match)))
                summaries.append(
                    dict(excluded=len(target), overlap=len(set(target).intersection(match)))
                )
            result[label] = summaries
        ledger[key] = result
    records = []
    for b in BLOCKS:
        for a in ARMS:
            records.append(dict(block=b, arm=a, batches=ledger[b, a]))
    return dict(analysis_units=len(targets), conditions=records)


def exercise(item):
    """Recount authority from serialized actions, without using any outcome."""
    current = item["native"]
    actor, _, action, _, scores = current
    at_risk = bool(scores and any(x is not None for x in scores[1:]))
    possible = bool(scores and len(scores) == 3 and scores[2] is not None)
    differs = {k: int(u[2] != v[2]) for k, (u, v) in item["forced"].items()}
    need(at_risk or not any(differs.values()))
    return dict(
        exposed=int(actor == 4),
        legal=int(at_risk),
        restore=int(possible),
        exposed_legal=int(actor == 4 and at_risk),
        exposed_restore=int(actor == 4 and possible),
        **{"changes_" + k: v for k, v in differs.items()},
    )


class Audit:
    def __init__(self, targets, histories, scope):
        self.targets = targets
        self.scope = scope
        self.versions = {key: succession.drafts(v.offers) for key, v in histories.items()}
        self.events = Taxonomy(scope)
        self.claims = Claims(histories)
        self.ledger = defaultdict(lambda: Panel(targets))
        self.authority = defaultdict(Counter)
        self.native = defaultdict(Counter)

    def add(self, b, book, entries, ratings, scored, contrasts):
        j = book.unit
        for a in ARMS:
            archive = entries[a]
            result = scored[a]
            self.events.add(b, j, a, self.versions[b, a], archive, ratings[a], book, result)
            self.claims.add(b, a, book, archive, result)
            self.ledger[a, "history"].add(b, j, changes(result))
            self.ledger[a, "omission"].add(b, j, ablation(result))
            self.ledger[a, "turn23"].add(b, j, two_to_three(result, archive))
            if self.scope == 5:
                stats = transfer(result, a)
                self.ledger[a, "fifth"].add(b, j, stats)
                item = archive["fifth"]["fresh"]
                counts = exercise(item)
                flag = counts["exposed"] * counts["changes_" + a]
                counts.update(assigned=1, bound=flag)
                self.authority[b, a].update(counts)
                authority = stats["fresh/authority"]
                need(abs(authority) <= DEN * flag)
                self.native[b, a].update(
                    dict(assigned=1, authority=authority, gain=stats["fresh/native"])
                )
                if a == "matched":
                    need(contrasts["successor/authority"] == 3 * authority)
        if self.scope == 5:
            cross = isolation(scored)
            self.ledger["pooled", "judges"].add(b, j, cross)
            value = cross["fresh/matched_sum_all"]
            need(contrasts["successor/common"] == value)
            for a in ARMS[1:]:
                need(contrasts["successor/vs_" + a] == value - cross["fresh/" + a + "_sum_all"])

    def attribution(self, prior):
        n = len(self.targets)
        need((prior["scope"], prior["blocks"], prior["components"]) == (self.scope, 8, n))
        if self.scope == 4:
            need(prior["fifth"] is None and not self.authority and not self.native)
            return None
        output = {}
        for a in ARMS:
            expected = prior["fifth"][a]
            active = Counter()
            audit = Counter()
            for b in BLOCKS:
                counts = self.authority[b, a]
                need(dict(counts) == expected["by_block"][b])
                active.update(self.native[b, a])
                audit.update(counts)
            need(dict(audit) == expected["overall"])
            need(list(expected["absolute_bound"]) == [audit["bound"], 8 * n])
            need(abs(active["authority"]) <= DEN * audit["bound"])
            value = active["authority"]
            output[a] = dict(
                assigned=8 * n,
                exposed=audit["exposed"],
                differences_on_exposure=audit["bound"],
                population_effect=[value, DEN * 8 * n],
                native_gain=[active["gain"], DEN * 8 * n],
                conditional_on_exposure=None
                if not audit["exposed"]
                else [value, DEN * audit["exposed"]],
            )
        return output

    def summarize(self, books, prior, log):
        n = len(self.targets)
        structure = defaultdict(dict)
        for (a, name), p in self.ledger.items():
            structure[a][name] = p.totals()
        checks = self.claims.report(n)
        need(len(checks) == 24 * self.scope)
        return dict(
            descriptive=dict(
                components=n,
                blocks=8,
                scope=self.scope,
                effects=dict(structure),
                publisher_deletion=None,
                publisher_information="unavailable",
                publisher_reason="No publisher identifier in the authorized projection",
            ),
            terminal_errors=self.events.report(n * 8),
            claims=checks,
            authority=self.attribution(prior),
            fixed=fixed_methods(books, self.targets),
            omission=omissions(log, self.targets),
        )
