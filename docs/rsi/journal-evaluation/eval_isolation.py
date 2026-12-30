"""Two offline decision audits. Neither process receives the target outcome matrices."""

from collections import Counter
import sys

import eval_archive as files
from eval_inputs import ARMS, BLOCKS, HERE, HOME, IDS, LEARN, blind, decode, read_authors
from eval_paths import generate
from eval_alt_policy import Reference
from eval_alt_paths import verify_block
from eval_alt_ranks import identical
from transport import digest, need, pack


def progress(block, arm):
    print("verified input calculation", block, arm, flush=True)


def recovered(data, authors, callback=None):
    hashes = {}
    for name, items in generate(data, authors, callback):
        need(name in files.CHOICES and name not in hashes)
        hashes[name] = digest(files.payload(name, items))
    return hashes


def restricted(which, check=False):
    """The first cold pass cannot read even the original choices or authority counts."""
    need(which in ("stripped", "reference"))
    allowed = (
        *files.DRAFTS,
        files.PACKET,
        files.SUPPORT,
        files.PROTOCOL,
        *sorted(HERE.glob("*.py")),
    )
    if which == "reference":
        allowed += (*files.OPTIONS, files.OUTLINE, files.STRIPPED)
        output = files.ACTIONS
    else:
        output = files.STRIPPED
    if check:
        allowed += (output,)
    else:
        files.absent((*files.LATE, *files.BEYOND, *files.FINAL, output))
        if which == "stripped":
            files.absent((files.ACTIONS,))
    files.lockdown(allowed, () if check else (output,))
    guard_probe(HERE / "STRATA.md")


def guard_probe(forbidden):
    try:
        forbidden.read_bytes()
    except PermissionError as exc:
        need(str(exc) == "outside the replay input")
        return
    raise ValueError("file input guard inactive")


def inputs():
    registration = blind.load(files.PROTOCOL)
    released = blind.load(files.SUPPORT)
    scope = files.authorize(registration, released)
    packet = blind.load(files.PACKET)
    return packet, released["plan"], scope


def stripped(key, check=False):
    need(blind.f.hexadecimal(key))
    restricted("stripped", check)
    packet, plan, scope = inputs()
    data = decode(packet, plan, scope)
    hashes = recovered(data, read_authors(scope), progress)
    need(
        digest(pack(files.outline(scope, hashes))) == key,
        "different actions after removing terminal matrices",
    )
    need(inputs() == (packet, plan, scope))
    token = files.receipt(files.STRIPPED, files.stripped_record(scope, key), check)
    print("stripped", scope, token)


def count_rows(records, arm):
    result = Counter()
    for row in records:
        test = row["arms"][arm]["fifth"]["fresh"]
        actual = test["native"]
        scores = actual[4]
        has = bool(scores and (scores[1] is not None or len(scores) == 3))
        can_return = bool(scores and len(scores) == 3)
        exposure = actual[0] == 4
        result.update(
            dict(
                assigned=1,
                legal=int(has),
                restore=int(can_return),
                exposed=int(exposure),
                exposed_legal=int(exposure and has),
                exposed_restore=int(exposure and can_return),
            )
        )
        for role in ARMS:
            left, right = test["forced"][role]
            delta = int(left[2] != right[2])
            result["changes_" + role] += delta
            if role == arm:
                result["bound"] += int(exposure) * delta
                if exposure:
                    identical(right, actual, "exposed decision")
    return dict(result)


def verify_authority(audit, scope, n):
    expected = None
    if scope == 5:
        expected = {}
        for source in ARMS:
            rows = [audit[k, source] for k in BLOCKS]
            pooled = Counter()
            for c in rows:
                pooled.update(c)
            assigned = pooled["assigned"]
            need(assigned == len(BLOCKS) * n)
            expected[source] = dict(
                by_block=rows, overall=dict(pooled), absolute_bound=[pooled["bound"], assigned]
            )
    return dict(scope=scope, blocks=len(BLOCKS), components=n, fifth=expected)


def histories(records, scope):
    table = {(b, a): [] for b in BLOCKS for a in ARMS}
    for row in records:
        entry = table[row["block"], row["arm"]]
        need(len(entry) + 1 == row["generation"])
        entry.append(row["proposal"])
    need(all(len(v) == 5 for v in table.values()))
    return {(b, a): v[:scope] for (b, a), v in table.items()}


def reference(key, check=False):
    restricted("reference", check)
    packet, plan, scope = inputs()
    decode(packet, plan, scope)
    receipt = files.require_key(files.OUTLINE, key)
    identical(receipt, files.outline(scope, files.fixed(files.OPTIONS)), "stored action signatures")
    identical(
        blind.load(files.STRIPPED), files.stripped_record(scope, key), "terminal input exclusion"
    )
    engine = Reference(packet, LEARN, IDS)
    identical(
        files.table(HOME / "menus.jsonl"), [engine.menus[j] for j in IDS], "all menus and selectors"
    )
    plans = histories([row for path in files.DRAFTS for row in blind.load(path)["logs"]], scope)
    omissions = blind.load(HOME / "omissions.json")
    log = {(r["block"], r["arm"]): r["drops"] for r in omissions}
    need(len(omissions) == len(log) == 24)
    authority = {}
    for b in BLOCKS:
        actions = files.table(HOME / f"choices_{b}.jsonl")
        scores = files.table(HOME / f"ratings_{b}.jsonl")
        verify_block(engine, b, {a: plans[b, a] for a in ARMS}, actions, scores, log)
        if scope == 5:
            for arm in ARMS:
                authority[b, arm] = count_rows(actions, arm)
        print("reproduced block", b, flush=True)
    engine.memo.cache_clear()
    identical(
        verify_authority(authority, scope, len(IDS)),
        blind.load(HOME / "authority.json"),
        "authority",
    )
    need(inputs() == (packet, plan, scope))
    need(receipt == files.require_key(files.OUTLINE, key))
    identical(receipt, files.outline(scope, files.fixed(files.OPTIONS)), "unchanged action files")
    token = files.receipt(files.ACTIONS, files.audit_record(scope, key), check)
    print("second implementation", scope, token)


def sandbox_test():
    """Exercise the strict file filter with public synthetic examples only."""
    import eval_fixture

    prespecified = HERE / "eval_fixture.py"
    files.lockdown([prespecified])
    need(files.file_hash(prespecified))
    guard_probe(HERE / "STRATA.md")
    example = eval_fixture.make_evidence()
    from eval_inputs import encode

    sample = encode(example, "mock")
    author_records = eval_fixture.archive()
    from eval_inputs import authors

    view = decode(sample, "mock", 5, example.batches, example.targets)
    masks = authors(author_records, 5)
    events = generate(view, masks)
    name, items = next(events)
    need(name == "menus.jsonl")
    engine = Reference(sample, view.batches, view.targets)
    identical(items, [engine.menus[j] for j in view.targets], "isolated menu")
    need(next(events)[0] == "choices_0.jsonl")
    print("bounded synthetic replay passed")


if __name__ == "__main__":
    args = sys.argv[1:]
    methods = {"--stripped": stripped, "--reference": reference}
    if args == ["--sandbox-test"]:
        sandbox_test()
    elif len(args) == 2 and args[0].removesuffix("-check") in methods:
        methods[args[0].removesuffix("-check")](args[1], args[0].endswith("-check"))
    else:
        raise SystemExit(
            "Use --stripped or --reference with the original action digest, optionally append -check to the flag"
        )
