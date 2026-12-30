"""In-memory rehearsal. Invented numbers only. No outputs are stored as study data."""

import gc
import json
from random import Random
import sys
from time import monotonic

import eval_inputs as ei
import eval_archive as files
import eval_fixture as fixture
import eval_journal as journal
import eval_isolation as isolation
from eval_alt_paths import verify_block
from eval_alt_policy import Reference
from eval_alt_ranks import identical, recompute
import eval_paths
import eval_scoring as final
import eval_strata as strata
from transport import digest, need, pack
import trial


def simulated_panels(scope):
    rng = Random(72419)
    material, answers = fixture.synthetic_full(scope)
    # Independent synthetic feature levels with ties, plus a signed scoring vector.
    for j in range(500, 661):
        for s in range(2):
            for k in range(8 + s):
                x = [[250000 * rng.randrange(5) for _ in range(12)] for _ in range(12)]
                for col in range(12):
                    x[rng.randrange(12)][col] = trial.UNIT
                material[1][j][s][k] = x
    beta = [rng.randint(-trial.UNIT, trial.UNIT) for _ in range(12)]
    withheld = answers.pop("test")
    return material, answers, withheld, beta


def draw(scope, tiny=False):
    """Exercise carry, repeat, displaced entries, variable memory and alternative judges."""
    data = fixture.archive()
    prior = {(b, a): trial.INITIAL for b in ei.BLOCKS for a in ei.ARMS}
    for lst in data.values():
        for row in lst:
            b, a, g = row["block"], row["arm"], row["generation"]
            old = prior[b, a].export()
            if row["proposal"] is not None and not tiny:
                v = row["proposal"]["algorithm"]
                if (b + g) % 3 == 1:
                    v.update(
                        choose=["sub", ["add", "d", ["mul", b / 8, "m"]], ["mul", 0.25, "s"]],
                        weight=["max", 0.1, ["add", "j", "v"]],
                        partition=["sub", "w", "f"],
                    )
                if g == 3 and b % 2:
                    v["approve"] = ["sub", ["add", "d", ["mul", 0.25, "a"]], ["mul", b / 8, "s"]]
                row["proposal"]["algorithm"] = trial.Program(v).export()
                row["proposal"]["lever"] = ei.study.LEVERS[(b + g) % 5]
                row["proposal"]["aim"] = ei.study.writers.AIMS[(b + g) % 6]
            issued = ei.study.writers.program(row["proposal"])
            prior[b, a] = issued or prior[b, a]
            now = prior[b, a].export()
            row["draft"] = now
            row["changed"] = [k for k in ei.study.LEVERS if old[k] != now[k]]
    return data, ei.authors(data, scope)


def encode_actions(evidence, histories, progress=None):
    output = {}
    for key, val in eval_paths.generate(evidence, histories, progress):
        need(key in files.CHOICES and key not in output)
        output[key] = files.payload(key, val)
    need(tuple(output) == files.CHOICES)
    return output


def reader(blobs):
    def read(k):
        src = blobs[k]
        if k.endswith(".jsonl"):
            return [json.loads(line) for line in src.splitlines()]
        return json.loads(src)

    return read


def independent(packet, scope, raw, read, batches, targets, progress=None):
    engine = Reference(packet, batches, targets)
    actual = read("menus.jsonl")
    identical(actual, [engine.menus[j] for j in targets], "menus")
    history = isolation.histories([row for p in files.PHASES for row in raw[p]], scope)
    audit = {}
    drops = {(log["block"], log["arm"]): log["drops"] for log in read("omissions.json")}
    for b in ei.BLOCKS:
        entries = read(f"choices_{b}.jsonl")
        ratings = read(f"ratings_{b}.jsonl")
        verify_block(engine, b, {a: history[b, a] for a in ei.ARMS}, entries, ratings, drops)
        if scope == 5:
            for a in ei.ARMS:
                audit[b, a] = isolation.count_rows(entries, a)
        if progress:
            progress(b)
    identical(
        isolation.verify_authority(audit, scope, len(targets)), read("authority.json"), "authority"
    )
    engine.memo.cache_clear()


def results(scope, histories, truth, read, targets, draws=None, progress=None):
    flags = [(j % 2, int(j % 4 in (1, 2))) for j in targets]
    groups = strata.partition(flags, targets)
    outputs = {}
    for key, items in final.scorecard(
        targets, scope, histories, truth, read, groups, draws, progress
    ):
        need(key not in outputs and key in files.MEASURES)
        outputs[key] = files.payload(key, items)
    need(set(outputs) == set(files.MEASURES))
    return outputs


def rehearse(scope):
    start = monotonic()

    def log(*fields):
        print("synthetic only", scope, round(monotonic() - start, 1), *fields, flush=True)

    material, opened, withheld, beta = simulated_panels(scope)
    inputs, packet = journal.packet(material, opened, scope, beta)
    need(files.payload("late_packet.json", packet))
    raw, writers = draw(scope)
    log("simulated queries", len(opened["support"]["rows"]))
    outputs = encode_actions(inputs, writers, lambda b, a: log("choices", b, a))
    log(
        "actions total bytes",
        sum(map(len, outputs.values())),
        "max",
        max(map(len, outputs.values())),
    )
    gc.collect()
    verified = ei.decode(json.loads(pack(packet)), packet["plan"], scope)
    stripped = isolation.recovered(verified, writers, lambda b, a: log("stripped", b, a))
    need(stripped == {k: digest(v) for k, v in outputs.items()})
    gc.collect()
    read = reader(outputs)
    independent(packet, scope, raw, read, ei.LEARN, ei.IDS, lambda b: log("independent", b))
    gc.collect()
    opened["test"] = withheld
    truth = ei.terminal_panels(material, opened, scope, beta)
    identical(truth, recompute(material, opened, beta, scope, True), "synthetic test ranks")
    summary = results(scope, writers, truth, read, ei.IDS, progress=lambda b: log("outcomes", b))
    fields = json.loads(summary["estimates.json"])
    need(fields["draws"] == 50000 and fields["estimable"] == (57 if scope == 5 else 53))
    log("outcome bytes", sum(map(len, summary.values())), "max", max(map(len, summary.values())))
    log("rehearsal checks passed", len(outputs), len(summary), fields["estimable"], fields["draws"])


if __name__ == "__main__":
    ei.blind.prevent_private()
    if sys.argv[1:] not in (["--four"], ["--five"]):
        raise SystemExit("Use --four or --five to test on simulated data")
    rehearse(4 if sys.argv[1] == "--four" else 5)
