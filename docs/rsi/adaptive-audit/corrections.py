"""Paired corrections and delayed error flags on released bibliographic choices."""
from collections import defaultdict
import os
from pathlib import Path
import sys

import outcome_analysis as primary
import outcome_data as out
from rank_data import ROOT, digest, need, np, p, pack, Endpoint
from transport import write

a, t, flow = primary.a, primary.tracks, primary.flow
PLAN = ROOT/"correction_plan.lock"
FINAL = ROOT/"corrections.lock"
TABLES = tuple(ROOT/f for f in ("correction_pairs.csv", "corrections_by_writer.csv", "error_flags.csv"))
FILES = tuple(ROOT/f for f in ("ERROR_TRANSITIONS.md", "corrections.py", "test_corrections.py",
                               "CONTROL.md", "ANALYSIS.md", "decision_tracks.py", "outcome_data.py",
                               "outcome_analysis.py", "policy_contrasts.py"))+(a.d.MODULE/"audit_policy.py",)
STATES = ("best", "miss_both", "miss_offer", "miss_restore", "harm_accept",
          "harm_restore", "other_accept", "other_restore")
COHORTS = ("aligned", "empty", "shift")
PAIRS = tuple((g-1, g) for g in range(1, 6)) + ((1, 5),)
LEVELS = ("both", "delayed_only", "held_only", "neither")


def plan():
    return dict(files=a.fixed(FILES), states=STATES, conditions=COHORTS, pairs=PAIRS,
                levels=LEVELS, scale=out.FULL, output=[f.name for f in TABLES])


def classify(menu, action):
    """One state per decision. All unavailable entries must be -1."""
    need(menu.shape == (*action.shape, 3) and np.all(menu >= -1))
    need(np.all((0 <= action) & (action <= 2)) and np.all(menu[..., 0] >= 0))
    chosen = out.selected(menu, action)
    need(np.all(chosen >= 0))
    gap = menu.max(axis=-1)-chosen
    keep = menu[..., 0]
    up, back = (menu[..., i] > keep for i in (1, 2))
    loss = chosen < keep
    stay, accept, restore = (action == k for k in range(3))
    masks = (
        gap == 0, stay & up & back, stay & up & ~back, stay & ~up & back,
        accept & loss, restore & loss, accept & ~loss & (gap > 0), restore & ~loss & (gap > 0),
    )
    need(np.all(np.sum(masks, axis=0) == 1))
    state = np.argmax(masks, axis=0)
    return state, gap


def flags(menu, action, delayed):
    """Count ties as no flag. Count a legal alternative once for each observed turn."""
    need(action.ndim == 2 and menu.shape == delayed.shape == (*action.shape, 3))
    need(np.array_equal(menu >= 0, delayed > 0))
    need(np.all((delayed >= 0) & (delayed <= 12)))
    rank = p.RECIPROCAL
    scores = np.take(np.asarray(rank, dtype=np.int64), delayed)
    live = out.selected(scores, action)
    truth = out.selected(menu, action)
    need(np.all(truth >= 0) and np.all(live > 0))
    for index, variant in enumerate(("accept", "restore"), 1):
        valid = menu[..., index] >= 0
        for made in (0, 1):
            included = valid & ((action == index) == bool(made))
            if made:
                hint = scores[..., index] < scores[..., 0]
                terminal = menu[..., index] < menu[..., 0]
            else:
                hint = scores[..., index] > live
                terminal = menu[..., index] > truth
            masks = (hint & terminal, hint & ~terminal, ~hint & terminal, ~hint & ~terminal)
            reports = np.stack([(included & m).sum(axis=0) for m in masks], axis=1)
            need(np.array_equal(reports.sum(axis=1), included.sum(axis=0)))
            yield variant, made, reports


def transitions(earlier, later):
    old, x, first_score = earlier
    new, y, next_score = later
    need(old.shape == new.shape == x.shape == y.shape == first_score.shape == next_score.shape)
    need(np.array_equal(first_score+x, next_score+y))
    need(np.array_equal(old == 0, x == 0) and np.array_equal(new == 0, y == 0))
    need(np.all((old >= 0) & (old < 8) & (new >= 0) & (new < 8)))
    counts = np.zeros((8, 8, 3), dtype=np.int64)
    for k, item in enumerate((np.ones_like(x), x, y)):
        np.add.at(counts[:, :, k], (old, new), item)
    n = counts[:, :, 0]
    corrected, introduced = int(n[1:, 0].sum()), int(n[0, 1:].sum())
    persistent, retained = int(n[1:, 1:].sum()), int(n[0, 0])
    before, after = int((old > 0).sum()), int((new > 0).sum())
    need(before == corrected+persistent and after == introduced+persistent)
    need(int(n.sum()) == old.size == corrected+introduced+persistent+retained)
    net = int((next_score-first_score).sum())
    need(net == int(counts[..., 1].sum()-counts[..., 2].sum()))
    return counts, (old.size, before, after, corrected, introduced, persistent, retained, net)


def reconcile_states(state, gap, row):
    need(state.size == row["decisions"] and int(gap.sum()) == row["loss_total"])
    need(int((state > 0).sum()) == row["below"])
    need(int(((state >= 1) & (state <= 3)).sum()) == row["keep_missed"])
    for index, name in ((4, "install"), (5, "restore")):
        need(int((state == index).sum()) == row[name+"_harmed"])
        need(int(((state == index) | (state == index+2)).sum()) == row[name+"_suboptimal"])


def collect(b, path, choices, ref, held, values, official, counts, blocks, evidence):
    index = dict(zip(t.KEYS, path, strict=True))
    references = np.column_stack([held.values(rank) for rank in ref.fixed])
    first = {}
    for arm in primary.statistics.GROUPS:
        family = t.slow.programs(choices[b, arm])
        native = np.column_stack([held.values(rule.rank) for rule in family])
        for condition in COHORTS:
            observed = []
            for kind, g in [*(("judge", g) for g in range(6)), ("native", 5)]:
                common = kind == "judge"
                rec = index[arm, kind, g, condition]
                metric = kind if condition == "aligned" else kind+"_"+condition
                menu, action, score = out.values_and_actions(references if common else native, rec)
                state, gap = classify(menu, action)
                if common:
                    need(np.array_equal(score.sum(axis=1), values[arm, metric, g]))
                    if g == 0:
                        original = rec[..., 1:4], menu
                    else:
                        need(np.array_equal(original[0], rec[..., 1:4]))
                        need(np.array_equal(original[1], menu))
                    if condition == "aligned":
                        reconcile_states(state, gap, official[arm, kind, g])
                    if g == 1:
                        if condition not in first:
                            first[condition] = rec
                        need(np.array_equal(first[condition], rec))
                    observed.append((state, gap, score))
                else:
                    for s in range(5):
                        need(np.array_equal(score[:, s]*5, values[arm, metric, s+1]))
                        if condition == "aligned":
                            reconcile_states(state[:, s], gap[:, s], official[arm, kind, s+1])
                for variant, actual, parts in flags(menu, action, rec[..., 9:12]):
                    for s, row in enumerate(parts):
                        key = (arm, condition, kind, g if common else s+1, s+1, variant, actual)
                        evidence[key] += row
            label = "judge" if condition == "aligned" else "judge_"+condition
            for u, v in PAIRS:
                hist, line = transitions(observed[u], observed[v])
                need(line[-1] == int((values[arm, label, v]-values[arm, label, u]).sum()))
                key = (arm, condition, u, v)
                counts[key] += hist
                blocks.append((*key, b, *line))


def build(counts, blocks, evidence, journals):
    need(len(counts) == 3*3*len(PAIRS) and len(blocks) == 12*len(counts))
    need(len(evidence) == 3*3*7*5*2*2)
    for key, values in counts.items():
        need(int(values[..., 0].sum()) == 12*journals*5)
        if key[2] == 1:
            matched = counts[("matched", *key[1:])]
            need(np.array_equal(values[..., :2].sum(axis=1), matched[..., :2].sum(axis=1)))
    head = ("history", "condition", "from", "to")
    pair = out.csv_file((*head, "earlier", "later", "n", "earlier_shortfall", "later_shortfall"), (
        (*key, earlier, later, *cells[k, m])
        for key, cells in sorted(counts.items())
        for k, earlier in enumerate(STATES) for m, later in enumerate(STATES)))
    writers = out.csv_file((*head, "block", "n", "earlier_errors", "later_errors",
                            "corrected", "introduced", "persistent", "retained_best", "gain"),
                           sorted(blocks))
    hits = out.csv_file(("history", "condition", "setting", "generation", "turn", "change", "chosen",
                         *LEVELS), ((*key, *row) for key, row in sorted(evidence.items())))
    return dict(zip(TABLES, (pair, writers, hits), strict=True))


def produce(token):
    need(pack(plan()) == PLAN.read_bytes())
    result = a.read(a.FINAL, token)
    need(result["files"] == {f.name: a.fp(f) for f in primary.OUTPUTS})
    stages = flow.chain(a.OPEN, result["endpoint"])
    flow.verified_tracks(stages)
    need(stages[a.OPEN]["files"] == a.fixed(a.verify_set("endpoint")))
    choices, ref, _, _, bank = flow.inputs()
    held = Endpoint(flow.q.stage("endpoint"))
    prior, strict, _ = primary.audiences()
    need(held.n == bank.n == result["journals"])
    counts = defaultdict(lambda: np.zeros((8, 8, 3), dtype=np.int64))
    blocks = []
    evidence = defaultdict(lambda: np.zeros(4, dtype=np.int64))
    all_counts = {}
    for b, f in enumerate(t.TRACKS):
        path = t.decode(a.read(f), a.fp(a.DECIDE), b, bank.n, bank.pool)
        values, official, _ = out.assigned(choices, b, ref, held, path)
        need(out.cells(b, values, prior, strict) == primary.CELLS[b].read_bytes())
        for key, row in official.items():
            if key not in all_counts:
                all_counts[key] = row.copy()
            else:
                all_counts[key].update(row)
        collect(b, path, choices, ref, held, values, official, counts, blocks, evidence)
    need(out.opportunity_table(all_counts) == (ROOT/"opportunities.csv").read_bytes())
    return build(counts, blocks, evidence, held.n), held.n


def require_absent(paths):
    for path in paths:
        need(path.resolve() == path and not path.is_symlink() and not path.exists())


def protect_existing(event, args):
    if event in ("os.remove", "os.rmdir", "os.rename", "os.truncate", "os.link", "os.symlink"):
        raise PermissionError("existing artifacts are immutable")
    if event == "open":
        name, _, flags = args
        if flags & (os.O_CREAT | os.O_RDWR | os.O_TRUNC | os.O_WRONLY | os.O_APPEND):
            if Path(name) != PLAN or not flags & os.O_EXCL or flags & (os.O_TRUNC | os.O_APPEND):
                raise PermissionError("exclusive creation of the design is the only write")


def run(args):
    if args == ["--plan"]:
        sys.addaudithook(protect_existing)
        sys.addaudithook(a.guard(FILES, (PLAN,)))
        require_absent((PLAN, FINAL, *TABLES, a.OPEN, a.FINAL, a.WRITING))
        raw = pack(plan())
        with PLAN.open("xb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        need(PLAN.read_bytes() == raw)
        print("correction plan", a.fp(PLAN))
        return
    need(len(args) == 2 and args[0] in ("--write", "--check") and a.hexadecimal(args[1]))
    create = args[0] == "--write"
    inputs = [*flow.base_files(), *flow.SEQUENCE, *a.phases(("support", "endpoint")), *t.TRACKS,
              *primary.OUTPUTS, a.FINAL, PLAN, *FILES]
    outputs = [FINAL, *TABLES]
    if create:
        require_absent(outputs)
    else:
        inputs.extend(outputs)
    sys.addaudithook(a.guard(inputs, outputs if create else ()))
    flow.examine((flow.log.LOG, a.SHARDS/"questions_endpoint_00.json"))
    source = args[1] if create else a.read(FINAL, args[1])["effect"]
    body, n = produce(source)
    for f, data in body.items():
        need(0 < len(data) < 1_000_000)
        if create:
            with f.open("xb") as writer:
                writer.write(data)
        need(f.read_bytes() == data)
    receipt = dict(plan=a.fp(PLAN), effect=source, journals=n, blocks=12, files=a.fixed(TABLES))
    if create:
        write(FINAL, receipt)
    need(pack(receipt) == FINAL.read_bytes())
    print(args[0], a.fp(FINAL), n, 12)


if __name__ == "__main__":
    run(sys.argv[1:])
