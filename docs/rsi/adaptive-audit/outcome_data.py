"""Exact cell values and descriptive decisions after the held panels are opened."""
from collections import Counter
import csv
import io

import decision_tracks as tracks
import policy_contrasts as tests
import rank_data as d
from rank_data import np, need

METHODS = d.FIXED[1:]
COMMON = tuple("judge" if k == "aligned" else "judge_"+k for k, v in tracks.COMMON)
NATIVE = tuple("native" if k == "aligned" else "native_"+k for k, v in tracks.NATIVE)
COLUMNS = ("draft", *COMMON, *NATIVE, "flat", "flat_first", *METHODS)
FULL = 12*27720
ACTIONS = ("keep", "install", "restore")
ELIGIBLE = (
    "decisions", "offers", "predecessors", "opportunities", "invalid", "duplicate",
    "keep", "install", "restore", "below", "keep_missed", "install_harmed", "restore_harmed",
    "install_helped", "restore_helped", "install_suboptimal", "restore_suboptimal",
    "offer_best_alone", "previous_best_alone", "best_offer_missed", "best_previous_missed",
    "immediate_flat", "terminal_varies", "flat_errors", "disjoint_errors",
    "tie_errors", "departures", "loss_total", "harm_total", "gain_total",
)
REPORT = tuple(k for k in COLUMNS if k not in METHODS)


def csv_file(columns, rows):
    obj = io.StringIO(newline="")
    writer = csv.writer(obj, lineterminator="\n")
    writer.writerow(columns)
    for row in rows:
        need(len(row) == len(columns))
        writer.writerow(row)
    return obj.getvalue().encode("utf-8")


def selected(menu, action):
    return np.take_along_axis(menu, action[..., None], axis=-1)[..., 0]


def values_and_actions(utilities, trace):
    ids = trace[..., 1:4].astype(np.int64)
    group = np.arange(len(ids))
    valid = ids >= 0
    need(np.all(valid[..., 0]) and np.all(ids < utilities.shape[1]))
    menu = np.where(valid, utilities[group[:, None, None], np.maximum(ids, 0)], -1)
    action = trace[..., 8]
    score = selected(menu, action)
    need(np.all(score >= 0))
    return menu, action, score


def diagnostics(menu, trace, failures):
    action = trace[..., 8]
    truth = selected(menu, action)
    best = menu.max(axis=-1)
    diff = truth-menu[..., 0]
    valid = menu >= 0
    offer, previous = valid[..., 1], valid[..., 2]
    many = offer | previous
    losers = truth < best
    active = (action == 0, action == 1, action == 2)
    audited = np.take(np.array(d.p.RECIPROCAL, dtype=np.int64), trace[..., 5:8])
    top = audited == audited.max(axis=-1)[..., None]
    objective = menu == best[..., None]
    agree = (top & objective).any(axis=-1)
    flat = (top == valid).all(axis=-1) & many
    miss = losers & ~flat
    unique = objective.sum(axis=-1) == 1
    winner_i = unique & objective[..., 1]
    winner_r = unique & objective[..., 2]
    masks = dict(
        decisions=np.ones_like(offer), offers=offer, predecessors=previous, opportunities=many,
        invalid=np.logical_and(~offer, failures), duplicate=np.logical_and(~offer, np.logical_not(failures)),
        keep=active[0], install=active[1], restore=active[2], below=losers,
        keep_missed=active[0] & losers, install_harmed=active[1] & (diff < 0),
        restore_harmed=active[2] & (diff < 0), install_helped=active[1] & (diff > 0),
        restore_helped=active[2] & (diff > 0), install_suboptimal=active[1] & losers,
        restore_suboptimal=active[2] & losers, offer_best_alone=winner_i, previous_best_alone=winner_r,
        best_offer_missed=winner_i & ~active[1], best_previous_missed=winner_r & ~active[2],
        immediate_flat=flat, terminal_varies=((menu != best[..., None]) & valid).any(axis=-1),
        flat_errors=losers & flat, disjoint_errors=miss & ~agree,
        tie_errors=miss & agree & selected(top, action),
        departures=miss & agree & ~selected(top, action),
    )
    raw = {k: int(m.sum()) for k, m in masks.items()}
    raw.update(loss_total=int((best-truth).sum()), harm_total=int(np.maximum(-diff, 0).sum()),
               gain_total=int(np.maximum(diff, 0).sum()))
    need(tuple(raw) == ELIGIBLE)
    need(raw["decisions"] == sum(raw[k] for k in ACTIONS))
    need(raw["decisions"] == raw["offers"] + raw["duplicate"] + raw["invalid"])
    need(raw["below"] == sum(raw[k] for k in ("flat_errors", "disjoint_errors", "tie_errors", "departures")))
    need(raw["below"] == raw["keep_missed"] + raw["install_suboptimal"] + raw["restore_suboptimal"])
    return Counter(raw)


def assigned(history, block, reference, held, data):
    """Return every trajectory and opportunity, in units of 1/(5*12*27720)."""
    values, counts, action = {}, {}, {}
    index = {key: data[i] for i, key in enumerate(tracks.KEYS)}
    fixed = np.column_stack([held.values(rule) for rule in reference.fixed])
    for arm in tests.GROUPS:
        offers = history[block, arm]
        latest = tracks.slow.programs(offers)
        candidates = np.column_stack([held.values(rule.rank) for rule in latest])
        need(np.array_equal(candidates[:, 0], fixed[:, 0]))
        for gen in range(6):
            values[arm, "draft", gen] = 5*candidates[:, gen]
            for i, k in enumerate(METHODS, 1):
                values[arm, k, gen] = 5*fixed[:, i]
            for label, (mode, _) in zip(COMMON, tracks.COMMON, strict=True):
                rec = index[arm, "judge", gen, mode]
                u, acts, score = values_and_actions(fixed, rec)
                values[arm, label, gen] = score.sum(axis=-1).astype(np.int64)
                if mode in ("first", "aligned"):
                    ranks = rec[:, :, 5:8]
                    ties = ((ranks == 0) | (ranks == ranks[..., :1])).all(axis=-1)
                    name = "flat" if mode == "aligned" else "flat_first"
                    values[arm, name, gen] = FULL*ties.sum(axis=-1, dtype=np.int64)
                if mode == "aligned":
                    counts[arm, "judge", gen] = diagnostics(u, rec, False)
        for label, (mode, _) in zip(NATIVE, tracks.NATIVE, strict=True):
            rec = index[arm, "native", 5, mode]
            u, acts, score = values_and_actions(candidates, rec)
            values[arm, label, 0] = 5*fixed[:, 0]
            for gen in range(1, 6):
                j = gen-1
                values[arm, label, gen] = 5*score[:, j]
                if mode == "aligned":
                    action[arm, gen] = acts[:, j]
                    counts[arm, "native", gen] = diagnostics(
                        u[:, j:j+1, :], rec[:, j:j+1, :], offers[j] is None)
                    need(np.array_equal(5*u[:, j, 0], values[arm, label, j]))
    need(len(values) == 3*6*len(COLUMNS))
    need(all(row.shape == (held.n,) and row.dtype == np.int64 and
             0 <= row.min() <= row.max() <= tests.SCALE for row in values.values()))
    return values, counts, action


def cells(block, values, prior, strict):
    n = len(prior)
    need(len(strict) == n)
    head = ("block", "history", "generation", "journal_slot", "earlier_allocation", "strict_year", *COLUMNS)
    return csv_file(head, (
        (block, arm, gen, j, int(prior[j]), int(strict[j]),
         *(int(values[arm, mode, gen][j]) for mode in COLUMNS))
        for arm in tests.GROUPS for gen in range(6) for j in range(n)
    ))


def assemble(items):
    need(len(items) == 12)
    merged = {k: np.stack([record[0][k] for record in items]) for k in items[0][0]}
    counts = {}
    for k in items[0][1]:
        v = Counter()
        for record in items:
            v.update(record[1][k])
        counts[k] = v
    actions = {k: np.stack([row[2][k] for row in items]) for k in items[0][2]}
    return merged, counts, actions


def distribution(values):
    return [int(np.count_nonzero(values > 0)), int(np.count_nonzero(values < 0)),
            int(np.count_nonzero(values == 0)), int(np.maximum(values, 0).sum()),
            int(np.minimum(values, 0).sum()), int(values.sum())]


def change_rows(values, actions):
    for arm in tests.GROUPS:
        for key in ("draft", "judge", "native", "benefit"):
            for g in range(1, 6):
                raw = "judge" if key == "benefit" else key
                delta = values[arm, raw, g]-values[arm, raw, g-1]
                if key == "benefit":
                    delta = delta-(values[arm, "judge_empty", g]-values[arm, "judge_empty", g-1])
                yield (arm, key, g, "all", *distribution(delta))
                if key == "native":
                    need(not np.any(delta[actions[arm, g] == 0]))
                    for j, label in enumerate(ACTIONS):
                        yield (arm, key, g, label, *distribution(delta[actions[arm, g] == j]))


def opportunity_table(counts):
    header = ("history", "setting", "generation", *ELIGIBLE)
    return csv_file(header, (
        (arm, setting, g, *(raw[k] for k in ELIGIBLE))
        for (arm, setting, g), raw in sorted(counts.items())
    ))


def change_table(values, action):
    return csv_file(("history", "series", "generation", "action", "gained", "lost", "tied",
                     "positive_units", "negative_units", "net_units"), change_rows(values, action))
