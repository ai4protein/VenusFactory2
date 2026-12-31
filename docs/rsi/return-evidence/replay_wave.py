"""Direct traversal of the two 384-pair waves with the independent stack implementation."""
from collections import defaultdict

from archive_client import need, pack, sha
from prior_pool import EARLIER
from read_casebooks import History as Original, COLUMNS, CRITERIA, highest
from read_controls import alt


class History(Original):
    def read(self, base, block, first=()):
        need(len(first) <= 1)
        reviewer = first[0] if first and first[0] is not None else alt.BASE
        order = base["orders"][block]
        schedule = [alt.BASE["rank"]] + [base["formulas"][i] for i in order]
        if first:
            schedule[2] = reviewer["rank"] if first[0] is not None else None
        start = 399 if first else 15
        cases = defaultdict(set)
        all_data = []
        for index in range(start, start + 384):
            pair = index - start
            sheets, hits = zip(*(self.evidence(r, index) for r in schedule), strict=True)
            stack, memory = [0], (0, 0)
            for t in range(1, 6):
                slots = alt.possible(stack, None if schedule[t] is None else t)
                _, fields, later = alt.views(t, slots, sheets, False)
                choice, _, args = alt.verdict(reviewer, fields, memory, False)
                alt.move(stack, choice, slots)
                new = hits[slots[choice]]
                was = hits[slots[0]]
                for opt, row in args.items():
                    other = hits[slots[opt]]
                    gain = other - was
                    advantage = other - (was if opt == choice else new)
                    error = -1 if opt == choice and gain < 0 else int(opt != choice and advantage > 0)
                    view = dict(row, y=alt.scale(gain, 16), l=alt.direction(gain), e=1000 * error,
                                w=1000 * int(opt == choice), j=alt.scale(advantage, 16))
                    need(set(view) == set(COLUMNS))
                    payload = (choice, later[opt] - later[0], tuple(view[k] for k in COLUMNS))
                    all_data.append(((pair, t, opt), payload, abs(advantage) if error else 0))
                    if gain != 0:
                        cases[CRITERIA[2 * (opt - 1) + int(gain < 0)]].add(pair)
                    if choice == 0 and gain > 0:
                        cases["missed"].add(pair)
                    if choice == opt and gain < 0:
                        cases[CRITERIA[4 + opt]].add(pair)
                memory = alt.advance(reviewer, args, memory, choice, later)
        return all_data, cases


def verify_first(history, report, groups, target):
    results, summary = [], {k: set() for k in CRITERIA}
    for b in range(12):
        bank, outcomes = history.read(report, b)
        results.append(bank)
        for k in outcomes:
            summary[k].update(outcomes[k])
    counts = {k: [len(rows), len({groups[j + 15][1] for j in rows})] for k, rows in summary.items()}
    failed = [k for k, (n, g) in counts.items() if n < 6 or g < 3]
    review = dict(opportunities=counts, failed=failed, size=list(map(len, results)),
                  fingerprints=[sha(pack(z)) for z in results])
    need(pack(review) == pack(target), "opportunity counts or comparison tuples differ")
    return results
