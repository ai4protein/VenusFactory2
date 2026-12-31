"""Numerical teaching waves. No endpoints, files, remote calls or text."""

from dataclasses import dataclass

from decision_trace import Episode, a, need, p
from shortlists import Marked, fit_set, prior, shortlist, support

ARMS = ("matched", "displaced", "withheld")
FIELDS = ("keep", "install", "restore", "missed", "harmful_install", "harmful_return",
          "below", "offer", "back")
NAMES = ("native", "fixed", "masked", "probe", "base_probe", "cumulative")
FIELDS_REPORT = ("offers", "paths", "ranking", "authority", "changes", "examples", "transfers")


@dataclass(frozen=True, slots=True)
class Example:
    support: Marked
    target: Marked

    def __post_init__(self):
        need(type(self.support) is type(self.target) is Marked)


def displace(wave):
    need(type(wave) is tuple and len(wave) == 15 and all(type(v) is Example for v in wave))
    return tuple(Example(Marked(x.support.document, y.support.mask), Marked(x.target.document, y.target.mask))
                 for x, y in zip(wave, wave[1:] + wave[:1], strict=True))


def base_summary(fitting, controls):
    fit_set(fitting)
    need(len(controls) == 2 and not controls[0].quadratic and controls[1].quadratic)
    means, counts = [], []
    for flag in (0, 1):
        vectors = [row for doc in fitting for j, row in enumerate(doc.document.vectors)
                   if int(bool(doc.mask & (1 << j))) == flag]
        counts.append(len(vectors))
        means.append([p.scaled(sum(z), len(vectors) * 1000) for z in zip(*vectors)] if vectors else None)
    directions = [[prior(p.Polynomial.parse("rank", sign + letter), fitting)
                   for letter in p.FEATURE] for sign in ("1", "-1")]
    return dict(counts=counts, mean=means, single=directions,
                reference=[prior(r, fitting) for r in (p.INITIAL.rank, *controls)])


def apply(values, indices):
    return tuple(None if i is None else values[i] for i in indices)


def carried(lineage):
    return next(r for r in reversed(lineage) if r is not None)


def outcome_counts(choice, hits):
    top = max(x for x in hits if x is not None)
    bad = int(hits[choice] < top)
    hurt = hits[choice] < hits[0]
    return tuple(map(int, (choice == 0, choice == 1, choice == 2, choice == 0 and bad,
                           choice == 1 and hurt, choice == 2 and hurt, bad,
                           hits[1] is not None, hits[2] is not None)))


def aggregate(records):
    return [list(map(sum, zip(*(v[j] for v in records)))) if records else [0] * len(FIELDS)
            for j in (0, 1)]


def distinct(records, k):
    # All sorting fields precede the payload, including the pair number.
    seen, selected = set(), []
    for _, _, j, _, _, row in sorted(records, key=lambda t: t[:-1]):
        if j not in seen:
            seen.add(j)
            selected.append(row)
            if len(seen) == k:
                break
    return selected


def rating(rows, values):
    return tuple(values[step.ranks[step.action]] for step in rows)


def errors_for_review(episode, rows, i, values):
    # Transfer is graded on the very next, factual menu. No alternate later path.
    step, later = rows[i], rows[i + 1]
    chair, available = step.transfer, step.reviewers
    prefix = tuple(v.ranks for v in rows[:i + 1])
    before, after = [], []
    for j in available:
        if j is None:
            before.append(None)
            after.append(None)
            continue
        seq = episode.past(episode.menu[j], (*prefix, later.ranks), False)[1]
        before.append(seq[:-1])
        after.append(seq[-1].choice)
    need(after[chair] == later.action and available[chair] == later.reviewers[0])
    delay = apply(later.later, after)
    target = apply(apply(values, later.ranks), after)
    errors = outcome_counts(chair, delay), outcome_counts(chair, target)
    comparison = []
    for option in (1, 2):
        view = None
        if before[option] is not None:
            features = a.comparison(before[0], before[option], return_to=option == 2,
                                    rival=before[3 - option] is not None)
            view = tuple(features[k] for k in p.PROBE)
        comparison.append(view)
    observed = [v for v in target if v is not None]
    grade = max(observed) - target[chair], max(observed) - min(observed)
    sample = [chair, comparison, delay, target]
    return errors, grade, sample


def collect_comparisons(row, target, current, pair, storage):
    view = row.observation.features()
    scored = p.after(view, row.memory, target, row.action, 16)
    for choice, data in scored.items():
        weight = current.select.score(data)
        delay = row.later[choice] - row.later[0]
        example = [row.action, delay, tuple(data[k] for k in p.CREDIT)]
        storage.append((-weight, 0, pair, row.turn, choice, example))


def report(menu, priors, wave):
    need(type(menu) is type(priors) is tuple and len(menu) == len(priors) and 2 <= len(menu) <= 5)
    need(menu[0] == p.INITIAL and all((r is None) == (w is None)
                                      for r, w in zip(menu, priors, strict=True)))
    need(type(wave) is tuple and len(wave) == 15 and all(type(v) is Example for v in wave))
    current = carried(menu)
    paths = [[] for _ in NAMES]
    offers, rank_errors, transfers, examples, review_errors, changes = [], [], [], [], [], []
    for pair, sample in enumerate(wave):
        scores = tuple(None if r is None else (shortlist(r.rank, sample.target.document)
                                               & sample.target.mask).bit_count() for r in menu)
        sheets = tuple(None if r is None else support(r.rank, sample.support, w)
                       for r, w in zip(menu, priors, strict=True))
        episode = Episode(menu, sheets)
        offers.append(scores)
        trajectories = []
        for k, label in enumerate(NAMES):
            method = "probe" if label == "base_probe" else label
            rule = p.INITIAL if label == "base_probe" else (
                current if label in ("fixed", "masked", "probe") else None)
            rows = episode.run(method, rule, details=True)[1]
            trajectories.append(rows)
            paths[k].append(rating(rows, scores))
        native, full, masked = trajectories[:3]
        changes.append([int(x.action != y.action) for x, y in zip(full, masked, strict=True)])
        need(changes[-1][0] == 0)
        for i, step in enumerate(native):
            target = apply(scores, step.ranks)
            rank_errors.append((outcome_counts(step.action, step.later), outcome_counts(step.action, target)))
            collect_comparisons(step, target, current, pair, examples)
            if i + 1 < len(native):
                errors, (loss, spread), row = errors_for_review(episode, native, i, scores)
                review_errors.append(errors)
                if errors[0][7] or errors[0][8]:
                    transfers.append((-loss, -spread, pair, i, 0, row))

    def rates(series):
        return [None if col[0] is None else p.scaled(sum(col), 16 * len(wave)) for col in zip(*series, strict=True)]

    result = dict(offers=rates(offers), paths=[rates(x) for x in paths],
                  ranking=aggregate(rank_errors), authority=aggregate(review_errors),
                  changes=list(map(sum, zip(*changes, strict=True))),
                  examples=distinct(examples, 6), transfers=distinct(transfers, 4))
    need(tuple(result) == FIELDS_REPORT)
    return result


def unavailable():
    return dict.fromkeys(FIELDS_REPORT)
