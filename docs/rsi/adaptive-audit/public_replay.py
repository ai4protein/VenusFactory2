"""Regenerate all decisions without reading action arrays or held observations."""
import sys

import hybrid_decisions as hybrid
from rank_data import digest, need, pack

a, flow, t = hybrid.a, hybrid.flow, hybrid.traces


def available():
    return (*flow.base_files(), *flow.SEQUENCE[:-1], *a.phases("support"),
            *hybrid.SPEC, hybrid.FIRST, hybrid.SECOND)


def excluded():
    return (*t.TRACKS, *hybrid.FILES, *a.phases("endpoint"), a.OPEN, a.FINAL, flow.log.LOG,
            *(a.SHARDS/p.name for p in a.phases(("fit", "support", "endpoint"))))


def crosscheck(stages, main, companion, primary, combinations):
    need(stages[a.ACTIONS]["confirm"] == stages[a.REPEAT]["confirm"] == stages[a.VERIFIED]["confirm"])
    need(stages[a.REPEAT]["scalar"] is False and stages[a.VERIFIED]["scalar"] is True)
    need(primary == stages[a.VERIFIED]["confirm"] and primary["count"] == stages[a.SUPPORT]["count"])
    need(len(primary["decisions"]) == len(combinations) == 12)
    need(main["runs"] == companion["runs"] == combinations and companion["scalar"] is True)
    need([row["block"] for row in combinations] == list(range(12)))
    for row, dest in zip(combinations, hybrid.FILES, strict=True):
        path = dest.relative_to(a.CODE).as_posix()
        need(main["files"][path] == row["decisions"])


def reproduce(scalar):
    choices, ref, training, data, bank = flow.inputs()
    ranks = flow.verify_rank.support(choices, ref, training, data, bank)
    checks, extra = [], []
    key = a.fp(a.VERIFIED)
    for block in range(12):
        original = t.generate(block, choices, ref, bank, scalar=scalar)
        checks.append(digest(t.bytes_of(original)))
        grouped = {h: t.slow.programs(choices[block, h]) for h in hybrid.ARMS}
        actions, detail, n = hybrid.compute(original, grouped, ref, bank, scalar)
        row = hybrid.record(block, actions, key)
        extra.append(dict(block=block, distinct=n, decisions=digest(pack(row)), details=detail))
        print("reconstructed", block, flush=True)
    primary = dict(count=bank.n, pool=bank.pool, scores=ranks, decisions=checks)
    return primary, extra


def run(args):
    need(len(args) == 3 and args[0] in ("--batched", "--scalar"))
    op, main, extra = args
    need(a.hexadecimal(main) and a.hexadecimal(extra))
    sources, prohibited = available(), excluded()
    need(set(sources).isdisjoint(prohibited))
    sys.addaudithook(a.guard(sources))
    flow.examine(prohibited)
    need(a.fp(a.VERIFIED) == main and a.fp(hybrid.SECOND) == extra)
    primary, combinations = reproduce(op == "--scalar")
    stages = flow.chain(a.VERIFIED, main)
    result, repeat = a.read(hybrid.FIRST), a.read(hybrid.SECOND, extra)
    need(result["inputs"] == a.fixed(hybrid.SPEC) and result["primary"] == main)
    need(repeat["check"] == a.fp(hybrid.FIRST))
    crosscheck(stages, result, repeat, primary, combinations)
    n = primary["count"]
    print(op, 12*t.COUNT*n*5, "primary decisions", 12*len(hybrid.COMBINATIONS)*n*5,
          "component decisions", digest(pack([primary, combinations])))


if __name__ == "__main__":
    run(sys.argv[1:])
