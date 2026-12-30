"""Custody of the support, action and terminal stages. No client calls."""

import sys
import eval_archive as files
import eval_alt_ranks as alt
import eval_inputs as ei
from eval_inputs import HOME, IDS, blind, study, teacher, capacity
import eval_paths
import eval_resources
import eval_strata
from transport import digest, need, pack


def safe_support(scope):
    ei.scope_check(scope)
    early = (HOME / "early.json", HOME / "teacher.json")
    return (*early, *files.MASKED[: scope - 3])


def stored(scope, terminal=False):
    paths = safe_support(scope) + ((HOME / "test.json",) if terminal else ())
    if scope == 4:
        files.absent((HOME / "extra.json",))
    files.absent(files.BEYOND)
    return {p.stem: blind.load(p) for p in paths}


def design():
    material = blind.public()
    teacher.first.review.receipt(material[0])
    groups = blind.a.role.group_sizes(blind.load(blind.LOCK)["counts"])
    ei.design_check(groups)
    answer = teacher.first.screened(blind.load(capacity.SCREEN))
    need(answer["design"] == digest(pack(material[0])))
    return material, answer["coefficients"]


def freeze():
    files.absent(files.ALL_LATE)
    initial = files.sources()
    scope = teacher.decision_scope()
    eval_strata.assigned()
    teacher.first.guard()
    material, beta = design()
    need(len(beta) == 12 and len(material[1]) == 661)
    need(len(ei.read_authors(scope)) == 24)
    manifest = files.specification(scope)
    need(manifest["files"] == initial)
    files.absent(files.ALL_LATE)
    key = files.receipt(files.PROTOCOL, manifest)
    need(files.protocol(key) == scope)
    print("frozen", scope, key, flush=True)


def packet(material, releases, scope, beta):
    ordinary = ei.evidence(material, releases, scope, beta)
    compressed = ei.encode(ordinary, material[0]["plan"])
    alt.identical(
        alt.recompute(material, releases, beta, scope), compressed, "independent support ranks"
    )
    return ordinary, compressed


def resources(scope):
    cohorts = {p: files.table(study.files(p)[0]) for p in files.PHASES}
    usage = eval_resources.report(cohorts, scope)
    for phase in files.PHASES:
        account = blind.load(study.files(phase)[3])["accounting"]["account"]["all"]
        group = usage["groups"][phase]
        need(account["status"] == group["statuses"])
        need(account["attempted"] == group["slots"])
        need(account["reconnects"] == group["reconnects"])
        need(account["model_confirmations"] == group["model_confirmations"])
        need(account["effort_confirmations"] == group["effort_confirmations"])
        for field, current in group["usage"].items():
            need(account["totals"][field] == current["total"])
            need(account["missing"][field] == current["missing"])
            need(account["measured_only"][field] == (current["measured_only"] or 0))
    return usage


def support_record(scope, material):
    return dict(
        scope=scope,
        method=files.file_hash(files.PROTOCOL),
        plan=material[0]["plan"],
        openings=files.fixed(safe_support(scope)),
        packet=files.file_hash(files.PACKET),
        resources=files.file_hash(files.RESOURCES),
        targets=len(IDS),
        terminal_visible=0,
        reconstruction=True,
    )


def request_support(key):
    files.absent(p for p in files.ALL_LATE if p != files.PROTOCOL)
    scope = files.protocol(key)
    need(teacher.decision_scope() == scope)
    data, beta = design()
    usage = resources(scope)
    before = {name: blind.load(HOME / (name + ".json")) for name in ("early", "teacher")}
    to_open = safe_support(scope)[2:]
    need(files.protocol(key) == scope)
    files.absent(p for p in files.ALL_LATE if p != files.PROTOCOL)
    late = {p.stem: blind.load(blind.labels(p.stem)) for p in to_open}
    _, compressed = packet(data, {**before, **late}, scope, beta)
    need(files.protocol(key) == scope)
    for p in to_open:
        files.receipt(p, late[p.stem])
    files.receipt(files.RESOURCES, usage)
    files.receipt(files.PACKET, compressed)
    pinned = files.receipt(files.SUPPORT, support_record(scope, data))
    print("support", scope, pinned, flush=True)


def replay_support(key):
    scope = files.protocol()
    record = files.require_key(files.SUPPORT, key)
    data, beta = design()
    need(pack(record) == pack(support_record(scope, data)))
    need(pack(resources(scope)) == files.RESOURCES.read_bytes())
    evidence, compressed = packet(data, stored(scope), scope, beta)
    need(files.PACKET.read_bytes() == pack(compressed))
    return scope, data, beta, evidence


def progress(b, a):
    print("calculated", b, a, flush=True)


def actions(key, check=False):
    if not check:
        files.absent((*files.BEFORE_TRUTH, *files.LATE, *files.BEYOND, *files.FINAL))
    scope, _, _, evidence = replay_support(key)
    authors = ei.read_authors(scope)
    signatures = {}
    for name, items in eval_paths.generate(evidence, authors, progress):
        need(name in files.CHOICES and name not in signatures)
        signatures[name] = files.receipt(HOME / name, items, check)
    need(signatures == files.fixed(files.OPTIONS))
    need(files.protocol() == scope and files.file_hash(files.SUPPORT) == key)
    record = files.outline(scope, signatures)
    new = files.receipt(files.OUTLINE, record, check)
    audit = blind.load(HOME / "authority.json")
    need(audit["scope"] == scope)
    if scope == 5:
        for a, case in audit["fifth"].items():
            print(a, case["overall"], case["absolute_bound"])
    print("choices", scope, new, flush=True)


def verified_choices(key):
    scope, material, beta, _ = replay_support(files.file_hash(files.SUPPORT))
    authorization = files.require_key(files.ACTIONS, key)
    outline = files.outline(scope, files.fixed(files.OPTIONS))
    previous = digest(pack(outline))
    need(previous == files.file_hash(files.OUTLINE))
    need(pack(files.stripped_record(scope, previous)) == blind.plain(files.STRIPPED).read_bytes())
    need(pack(authorization) == pack(files.audit_record(scope, previous)))
    return scope, material, beta


def terminal_receipt(scope, action_key):
    return dict(
        scope=scope,
        method=files.file_hash(files.PROTOCOL),
        actions=action_key,
        openings=files.fixed((*safe_support(scope), HOME / "test.json")),
        withheld=524 + (137 if scope == 4 else 0),
        queries=548,
        targets=len(IDS),
    )


def open_test(key):
    files.absent((*files.LATE, *files.BEYOND, *files.FINAL))
    scope, material, beta = verified_choices(key)
    need(teacher.decision_scope() == scope)
    need(files.protocol() == scope and files.file_hash(files.ACTIONS) == key and len(beta) == 12)
    records = stored(scope)
    files.absent((*files.LATE, *files.BEYOND, *files.FINAL))
    records["test"] = blind.load(blind.labels("test"))
    # Reconcile all commitment openings before permitting any utility calculation.
    test = ei.positions(material, records, scope, True)
    need(alt.recover(material, records, scope, True) == test)
    need(len(test) == 17 * 661 - 524 - (137 if scope == 4 else 0))
    files.receipt(HOME / "test.json", records["test"])
    token = files.receipt(files.TERMINAL, terminal_receipt(scope, key))
    print("terminal commitments", scope, token, flush=True)


def final_inputs(key):
    info = files.require_key(files.TERMINAL, key)
    scope, material, beta = verified_choices(info["actions"])
    need(pack(terminal_receipt(scope, info["actions"])) == pack(info))
    records = stored(scope, True)
    truth = ei.terminal_panels(material, records, scope, beta)
    alt.identical(
        alt.recompute(material, records, beta, scope, True),
        truth,
        "every terminal query and method",
    )
    return scope, truth


def main(args):
    allow = []
    if len(args) == 2 and args[0] == "--support":
        scope = files.require_key(files.PROTOCOL, args[1])["scope"]
        allow = [blind.labels(p.stem) for p in safe_support(scope)[2:]]
    if len(args) == 2 and args[0] == "--terminal":
        allow = [blind.labels("test")]
    blind.prevent_private(allow)
    if args == ["--freeze"]:
        freeze()
    elif args == ["--registration"]:
        print("scope", files.protocol(), "digest", files.file_hash(files.PROTOCOL))
    elif len(args) == 2 and args[0] == "--support":
        request_support(args[1])
    elif len(args) == 2 and args[0] == "--support-check":
        print("verified support", replay_support(args[1])[0])
    elif len(args) == 2 and args[0] in ("--actions", "--actions-check"):
        actions(args[1], args[0] == "--actions-check")
    elif len(args) == 2 and args[0] == "--verify-actions":
        print("verified choices", verified_choices(args[1])[0])
    elif len(args) == 2 and args[0] == "--terminal":
        open_test(args[1])
    else:
        raise SystemExit(
            "Use --freeze, --registration, --support, --support-check, --actions, --actions-check, --verify-actions or --terminal"
        )


if __name__ == "__main__":
    main(sys.argv[1:])
