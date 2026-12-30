"""Conditional replay of the three controller components, using support observations only."""
import base64
from dataclasses import replace
import sys

# Historical study modules temporarily add sibling directories to resolve their helpers.
# Contain those changes so that later imports resolve local files with shared names.
_search = sys.path[:]
try:
    import decision_flow as flow
    from rank_data import ROOT, digest, np, need, p, pack
finally:
    sys.path[:] = _search

a, traces = flow.a, flow.tracks
ARMS = traces.book.ARMS
COMBINATIONS = tuple((h, g, m) for h in ARMS for g in range(1, 6) for m in range(8))
LABELS = ("probe", "decision", "credit")
FAMILIES = (("probe",), ("install", "restore"), ("update",))
OBSERVED = traces.slow.Condition()
FILES = tuple(ROOT/f"mix_{i:02}.json" for i in range(12))
FIRST = ROOT/"hybrids.lock"
SECOND = ROOT/"hybrids_verified.lock"
SPEC = tuple(ROOT/name for name in (
    "MECHANISMS.md", "hybrid_decisions.py", "test_hybrid_decisions.py",
    "attribution.py", "test_attribution.py", "mechanism_tables.py", "test_mechanism_tables.py"))


def hybrid(old, new, bits):
    need(type(old) is p.Rule and type(new) is p.Rule)
    need(type(bits) is int and 0 <= bits <= 7)
    return replace(old, **{f: getattr(new, f) for i, group in enumerate(FAMILIES)
                           if bits & (1 << i) for f in group})


def altered(old, new):
    return tuple(any(getattr(old, f) != getattr(new, f) for f in group) for group in FAMILIES)


def acting(stage, ref, bank, rule):
    if stage is not None:
        return stage.run((rule,), OBSERVED, True)
    return np.array([[point.step for point in traces.slow.simulate(
        ref, bank, "evaluate", j, (rule,), OBSERVED, True)] for j in range(bank.n)], dtype=np.int16)


def compute(original, grouped, ref, bank, scalar):
    stage = None if scalar else traces.fast.Stage(ref, bank, "evaluate")
    paths = {}
    decisions, details = [], []
    for arm, generation, mask in COMBINATIONS:
        old, new = grouped[arm][generation-1:generation+1]
        rule = hybrid(old, new, mask)
        # Only these four polynomials affect scheduled comparisons. Reuse identical replays.
        cache = (rule.probe, rule.install, rule.restore, rule.update)
        if cache not in paths:
            paths[cache] = acting(stage, ref, bank, rule)
        view = paths[cache]
        g = generation-int(mask == 0)
        recorded = original[traces.KEYS.index((arm, "judge", g, "aligned"))]
        need(np.array_equal(view[..., 1:4], recorded[..., 1:4]))
        if mask in (0, 7):
            # The generation identifier in the synthetic one-rule history is always one.
            need(np.all(view[..., 0] == 1) and np.array_equal(view[..., 1:], recorded[..., 1:]))
        decisions.append(view[..., 8])
        details.append(digest(traces.bytes_of(view)))
    return np.stack(decisions).astype(np.uint8), digest(pack(details)), len(paths)


def record(block, values, bound):
    need(0 <= block < 12 and values.dtype == np.uint8)
    need(values.ndim == 3 and values.shape[0] == len(COMBINATIONS) and values.shape[2] == 5)
    need(2 <= values.shape[1] <= 384 and int(values.max()) <= 2 and not np.any(values[..., 0] == 2))
    raw = values.tobytes(order="C")
    return dict(block=block, support_verification=bound, shape=list(values.shape),
                order=COMBINATIONS, sha256=digest(raw), actions=base64.b64encode(raw).decode("ascii"))


def read_actions(item, block, n, key):
    raw = base64.b64decode(item["actions"], validate=True)
    values = np.frombuffer(raw, dtype=np.uint8).reshape(len(COMBINATIONS), n, 5)
    need(pack(item) == pack(record(block, values, key)))
    return values


def block_inputs(b, choices, bank):
    original = traces.decode(a.read(traces.TRACKS[b]), a.fp(a.DECIDE), b, bank.n, bank.pool)
    grouped = {arm: traces.slow.programs(choices[b, arm]) for arm in ARMS}
    return original, grouped


def verify_manifest(bound):
    first = a.read(FIRST)
    need(first["files"] == a.fixed(FILES) and first["inputs"] == a.fixed(SPEC))
    need(first["primary"] == bound == a.fp(a.VERIFIED))
    need(a.read(SECOND) == dict(check=a.fp(FIRST), scalar=True, runs=first["runs"]))
    return first


def prepare(bound, verify):
    versions = flow.chain(a.VERIFIED, bound)
    flow.verified_tracks(versions)
    choices, ref, _, _, bank = flow.inputs()
    results = []
    for i, name in enumerate(FILES):
        original, drafts = block_inputs(i, choices, bank)
        array, details, count = compute(original, drafts, ref, bank, verify)
        row = record(i, array, bound)
        need(np.array_equal(array, read_actions(row, i, bank.n, bound)))
        if not verify:
            a.write(name, row)
        results.append(dict(block=i, distinct=count, decisions=digest(pack(row)), details=details))
        print("checked" if verify else "computed", i, count, flush=True)
    return results


def main(args):
    need(len(args) == 2 and args[0] in ("--prepare", "--independent") and a.hexadecimal(args[1]))
    verify = args[0] == "--independent"
    inputs = [*flow.base_files(), *flow.SEQUENCE[:-1], *traces.TRACKS, *a.phases("support"), *SPEC]
    # The scalar pass regenerates all hybrid trajectories before reading any hybrid results.
    if verify:
        inputs.extend([FIRST, *FILES])
    outputs = [SECOND] if verify else [FIRST, *FILES]
    a.clear([*outputs, a.OPEN, *a.phases("endpoint")])
    sys.addaudithook(a.guard(inputs, outputs))
    flow.examine([flow.log.LOG, a.OPEN, *(a.SHARDS/f.name for f in a.phases("endpoint"))])
    bound = a.fp(a.VERIFIED)
    need(args[1] == (a.fp(FIRST) if verify else bound))
    results = prepare(bound, verify)
    metadata = dict(primary=bound, inputs=a.fixed(SPEC), files=a.fixed(FILES), runs=results)
    need(all(metadata["files"][f.relative_to(a.CODE).as_posix()] == row["decisions"]
             for f, row in zip(FILES, results, strict=True)))
    if verify:
        need(metadata == a.read(FIRST, args[1]))
        a.write(SECOND, dict(check=args[1], scalar=True, runs=results))
        verify_manifest(bound)
    else:
        a.write(FIRST, metadata)
    print(outputs[0].name, a.fp(outputs[0]))


if __name__ == "__main__":
    main(sys.argv[1:])
