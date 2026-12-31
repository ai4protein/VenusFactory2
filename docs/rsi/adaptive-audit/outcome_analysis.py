"""Score the locked decision traces and reconcile every analysis before release."""
import sys

import decision_flow as flow
import estimate_replay as independent
import independent_score as reviewer
import outcome_data as out
import policy_contrasts as statistics
from rank_data import ROOT, Endpoint, digest, need, np, pack

a, tracks = flow.a, flow.tracks
CELLS = tuple(ROOT/f"cell_{i:02}.csv" for i in range(12))
EXHIBITS = (
    "trajectories.csv", "writer_trajectories.csv", "strata_trajectories.csv",
    "opportunities.csv", "decomposition.csv", "estimates.json", "comparisons.csv",
)
OUTPUTS = (*CELLS, *(ROOT/q for q in EXHIBITS))
SCALE = statistics.SCALE
METRICS = (*out.COLUMNS, "benefit", "alignment", "acquisition")


def decimal(value):
    return f"{value:.9f}"


def summarize(values, arm, g, writers, journals):
    def mean(key):
        obj = values[arm, key, g][writers, :][:, journals]
        need(obj.size > 0)
        return int(obj.sum())/(obj.size*SCALE)
    levels = {label: mean(label) for label in out.COLUMNS}
    levels.update(benefit=levels["judge"]-levels["judge_empty"],
                  alignment=levels["judge"]-levels["judge_shift"],
                  acquisition=levels["judge"]-levels["judge_first"])
    return [decimal(levels[m]) for m in METRICS]


def population(values, n):
    return out.csv_file(("history", "generation", "writers", "journals", *METRICS), (
        (arm, g, 12, n, *summarize(values, arm, g, slice(None), slice(None)))
        for arm in statistics.GROUPS for g in range(6)
    ))


def blocks(values, n):
    return out.csv_file(("history", "generation", "writer_block", "journals", *METRICS), (
        (arm, g, i, n, *summarize(values, arm, g, slice(i, i+1), slice(None)))
        for arm in statistics.GROUPS for g in range(6) for i in range(12)
    ))


def strata(values, prior, strict):
    new = ~np.array(prior, dtype=bool)
    separated = np.array(strict, dtype=bool)
    views = (("outside", new), ("previous", ~new), ("strict", separated),
             ("tied", ~separated), ("outside_strict", new & separated))
    def rows():
        for name, mask in views:
            n = int(mask.sum())
            for arm in statistics.GROUPS:
                for g in range(6):
                    summary = summarize(values, arm, g, slice(None), mask) if n else [""]*len(METRICS)
                    yield (name, arm, g, n, *summary)
    return out.csv_file(("stratum", "history", "generation", "journals", *METRICS), rows())


def contrasts(report):
    headers = ("group", "effect", "mean", "joint_low", "joint_high",
               "lower_writers", "lower_journals", "lower_joint",
               "positive_after_deletions", "directional", "minimum", "passes")
    def table():
        for effect in report["effects"]:
            def norm(z):
                return decimal(z/effect["denominator"])
            bounds = effect["intervals"]
            parts = [bounds["joint"][0], bounds["joint"][1],
                     *(bounds[name][2] for name in ("writers", "journals", "joint"))]
            yield (effect["group"], effect["effect"], norm(effect["numerator"]),
                   *(norm(v) for v in parts), int(min(effect["omitted_worst"]) > 0),
                   int(effect["directional"]), decimal(effect["threshold"]/1000), int(effect["passes"]))
    return out.csv_file(headers, table())


def full_analysis(items, prior, strict):
    values, counts, actions = out.assemble(items)
    cells = statistics.paired(values)
    simulation = statistics.distributions(cells)
    stats = statistics.describe(cells, simulation)
    repeat = independent.verify(values, cells, simulation, stats)
    n = len(prior)
    need(n == stats["journals"] == len(strict))
    files = (population(values, n), blocks(values, n), strata(values, prior, strict),
             out.opportunity_table(counts), out.change_table(values, actions), pack(stats), contrasts(stats))
    return dict(zip(EXHIBITS, files, strict=True)), repeat, stats


def audiences():
    roster = flow.q.a.public()
    members = [v for v in roster["rows"] if v["stage"] == "evaluate"]
    prior = [v["prior"] for v in members]
    strict = [v["split"][0] < v["split"][1] for v in members]
    profile = roster["design"]["counts"]["test"]
    need(len(prior) == profile["n"] and sum(strict) == profile["strict_last"])
    need(len(prior)-sum(prior) == profile["outside"])
    return prior, strict, roster["mode"]


def score(key):
    stages = flow.chain(a.OPEN, key)
    flow.verified_tracks(stages)
    need(stages[a.OPEN]["files"] == a.fixed(a.verify_set("endpoint")))
    questions = flow.q.stage("endpoint")
    prior, strict, mode = audiences()
    need(len(prior) == len(questions) == stages[a.OPEN]["count"] == stages[a.SUPPORT]["count"])
    drafts, ref, _, _, bank = flow.inputs()
    held = Endpoint(questions)
    need(stages[a.OPEN]["scores"] == flow.verify_rank.terminal(drafts, ref, questions, held))
    blocks_observed, inspections, raw = [], [], {}
    for b, path in enumerate(tracks.TRACKS):
        trace = tracks.decode(a.read(path), a.fp(a.DECIDE), b, bank.n, bank.pool)
        args = drafts, b, ref, held, trace
        records = out.assigned(*args)
        inspections.append(reviewer.verify(*args, records))
        blocks_observed.append(records)
        raw[CELLS[b]] = out.cells(b, records[0], prior, strict)
        print("independent scores", b, flush=True)
    exhibits, checked, stats = full_analysis(blocks_observed, prior, strict)
    raw.update({ROOT/name: data for name, data in exhibits.items()})
    need(set(raw) == set(OUTPUTS))
    archive = a.read(a.ARCHIVE)
    complete = (archive["metered"] and archive["receipts"] == archive["executed"] == 156 and
                archive["binary_differences"] == archive["version_differences"] == 0)
    decision = dict(endpoint=key, source=mode, complete_client_record=complete,
                    observations=held.n*12, journals=held.n, blocks=12, controls=tracks.COUNT,
                    verified_cells=inspections, paired=checked, tests=stats["comparisons"],
                    directional=sum(v["directional"] for v in stats["effects"]),
                    groups=stats["criteria"], all_groups=stats["all_groups"],
                    eligible=bool(mode == "primary" and complete and stats["all_groups"]),
                    files={path.name: digest(value) for path, value in raw.items()})
    return raw, decision


def main(argv):
    need(len(argv) == 2 and argv[0] in ("--compute", "--replay", "--check") and a.hexadecimal(argv[1]))
    op, token = argv
    before = [*flow.base_files(), *flow.SEQUENCE, *tracks.TRACKS, *a.phases(("support", "endpoint"))]
    after = [*OUTPUTS, a.FINAL]
    if op == "--compute":
        a.clear(after)
        sys.addaudithook(a.guard(before, after))
        key = token
    else:
        sys.addaudithook(a.guard([*before, *after]))
        earlier = a.read(a.FINAL, token)
        key = earlier["endpoint"]
        need(earlier["files"] == {p.name: a.fp(p) for p in OUTPUTS})
    flow.examine((flow.log.LOG, a.SHARDS/"questions_endpoint_00.json"))
    if op == "--check":
        stages = flow.chain(a.OPEN, key)
        flow.verified_tracks(stages)
        need(stages[a.OPEN]["files"] == a.fixed(a.verify_set("endpoint")))
        print("verified public record", token)
        return
    files, record = score(key)
    for path, raw in files.items():
        need(0 < len(raw) < 6_000_000)
        if op == "--compute":
            with path.open("xb") as q:
                q.write(raw)
        need(path.read_bytes() == raw)
    if op == "--compute":
        a.write(a.FINAL, record)
    need(pack(record) == a.FINAL.read_bytes())
    print(op, a.fp(a.FINAL), record["paired"], record["groups"], record["eligible"])


if __name__ == "__main__":
    main(sys.argv[1:])
