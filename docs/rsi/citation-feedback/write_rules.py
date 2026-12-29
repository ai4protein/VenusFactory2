"""Prospective requests. No dispatch on import. Public replay does not require the source mirror."""

from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import re
import sys

from blind import LOCK as BLIND, pin, retain, signature
from experience import ARMS, AIMS, LEVERS, coded, context, feedback
from feasibility import SCREEN, development, summary
from open_keys import OUTPUT
from succession import drafts
from transport import HERE, digest, lines, need, pack, write
from trial import Program

ROOT = HERE.parent
for name in ("catalog-review", "decision-updaters", "reviewer-upgrades"):
    sys.path.append(str(ROOT / name))
import adapter  # noqa: E402
import provenance  # noqa: E402
from batch_log import Session  # noqa: E402

RESERVED = HERE.parents[3] / "citation-writers"
METHOD = HERE / "writing.lock"
ARCHIVE = "writer_archive.lock"
FILES = ("requests.jsonl", "attempts.jsonl", "histories.json", "submissions.json", "exceptions.json")
PROMPT = HERE / "instructions.txt"
FIELDS = (*LEVERS, "aim", "lever")
PROCEDURE = (
    "experience.py",
    "write_rules.py",
    "instructions.txt",
    "test_experience.py",
    "test_writing.py",
    "AUTHORING.md",
    "ANALYSIS.md",
    "contrasts.py",
    "test_contrasts.py",
)
EFFECTIVE = (
    "catalog-review/adapter.py",
    "catalog-review/access.py",
    "decision-updaters/provenance.py",
    "reviewer-upgrades/batch_log.py",
    *adapter.PINS,
)
N = 8
GENERATIONS = 4
CASES = N * GENERATIONS * len(ARMS)
STATUS = ("valid", "failed_delivery", "invalid_expression")


def settings():
    pin()
    sources = [
        BLIND,
        OUTPUT[0],
        SCREEN,
        *(HERE / f for f in PROCEDURE),
        *(ROOT / f for f in EFFECTIVE),
    ]
    return signature(sources)


def identity():
    payload = pack(settings())
    need(METHOD.read_bytes() == payload and not METHOD.is_symlink())
    return digest(payload)


def check_environment():
    import os

    runtime = adapter.runtime()
    import batch_log

    for obj, name in (
        (adapter, EFFECTIVE[0]),
        (provenance, EFFECTIVE[2]),
        (batch_log, EFFECTIVE[3]),
        (runtime, "bibliography-review/metering.py"),
        (runtime.delivery, "version-links/delivery.py"),
    ):
        need(Path(obj.__file__).resolve() == ROOT / name)
    need(runtime.delivery.LIMIT == 8000)
    need(
        all(
            os.getenv(k, "local").strip().lower() == "local"
            for k in ("WEBUI_V2_MODE", "VENUSFACTORY_RUNTIME_MODE")
        )
    )
    path = Path(os.environ["CODEX_APP_RUNTIME_CLI_PATH"])
    need(path.is_absolute() and path.is_file())
    return runtime


def prepare():
    groups, data, beta = development()
    result = summary(data, groups)
    result.update(coefficients=beta, origin=digest(pack(data)))
    need(SCREEN.read_bytes() == pack(result) and result["qualified"])
    return context(data, groups)


def parse(values):
    need(set(values) == set(FIELDS))
    e = {k: values[k] for k in LEVERS}
    aim, lever = (values[k].strip() for k in ("aim", "lever"))
    need(aim in AIMS and lever in LEVERS, "invalid prediction")
    return dict(algorithm=Program.decode(e).export(), aim=aim, lever=lever)


def program(sub):
    if sub is None:
        return None
    need(sub["aim"] in AIMS and sub["lever"] in LEVERS)
    p = Program(sub["algorithm"])
    need(pack(sub) == pack(dict(algorithm=p.export(), aim=sub["aim"], lever=sub["lever"])))
    return p


def request(arm, history, reports):
    need(arm in ARMS and len(history) + 1 == len(reports) <= GENERATIONS)
    current = drafts([program(o) for o in history])[-1]
    state = dict(
        available=int(arm != "absent"),
        generation=len(reports),
        draft=current.export(),
        offers=history,
        reports=[coded(r) for r in reports],
    )
    return PROMPT.read_text("ascii") + pack(state).decode("ascii")


def schedule():
    for g in range(GENERATIONS):
        for b in range(N):
            yield [(b, ARMS[(b + g + k) % 3], g + 1) for k in range(3)]


def case(b, arm, g):
    return f"citation-{b}-{arm}-{g}"


def validate(row):
    need(row["requested"] == "gpt-6.3-astra" and row["effort"] == "ultra")
    need(row["status"] in STATUS and not adapter.SERIOUS.intersection(row["issues"]))
    need(type(row["observed_model"]) is bool and type(row["observed_effort"]) is bool)
    need(row["issues"] == sorted(set(row["issues"])))
    need((row["status"] == "valid") == bool(row["rule"] is not None))
    need((row["status"] == "failed_delivery") == bool(row["issues"]))
    need(type(row["reconnections"]) is int and row["reconnections"] >= 0)
    need(type(row["seconds"]) in (int, float) and row["seconds"] >= 0)
    need(set(row["usage"]) == set(adapter.COUNTS))
    need(all(x is None or type(x) is int and x >= 0 for x in row["usage"].values()))
    provenance.check(row["usage"], row["total_source"])
    need(all(re.fullmatch("[a-f0-9]{64}", row[k]) for k in ("request", "receipt_digest")))
    return program(row["rule"])


def accounting(rows):
    need(len(rows) == len({r["case"] for r in rows}) == CASES)
    need(len({r["receipt_digest"] for r in rows}) == CASES)
    counts = {}
    ok = True
    for arm in (*ARMS, "all"):
        group = [r for r in rows if arm == "all" or f"-{arm}-" in r["case"]]
        need(len(group) == (CASES if arm == "all" else GENERATIONS * N))
        valid = [r for r in group if r["status"] == "valid"]
        by_turn = [sum(r["case"].endswith(f"-{g}") for r in valid) for g in range(1, GENERATIONS + 1)]
        ok = ok and (arm == "all" or (len(valid) >= 24 and min(by_turn) >= 4))
        totals = {}
        for name in adapter.COUNTS:
            v = [r["usage"][name] for r in group]
            totals[name] = sum(v) if None not in v else None
        counts[arm] = dict(
            reserved=len(group),
            valid=len(valid),
            by_turn=by_turn,
            outcome=Counter(r["status"] for r in group),
            reconnects=sum(r["reconnections"] for r in group),
            tokens=totals,
            sources=Counter(r["total_source"] for r in group),
            confirmed_model=sum(r["observed_model"] for r in group),
            confirmed_effort=sum(r["observed_effort"] for r in group),
        )
    complete = all(
        counts["all"]["tokens"][k] is not None
        for k in ("input_tokens", "output_tokens", "total_tokens")
    )
    return dict(advance=ok and complete, account=counts)


def experiment(send, waves):
    history = {(b, a): [] for b in range(N) for a in ARMS}
    exposures = {k: [] for k in history}
    feedback_log, submissions, rows = [], [], []
    for slots in schedule():
        jobs = []
        for b, arm, g in slots:
            key = b, arm
            past = history[key]
            report = feedback(waves[g - 1], arm, [program(o) for o in past])
            exposures[key].append(report)
            text = request(arm, past, exposures[key])
            name = case(b, arm, g)
            jobs.append((name, text, FIELDS, parse))
            feedback_log.append(dict(case=name, request=digest(text.encode()), summary=report))
        delivered = send(jobs)
        for (b, arm, g), job, row in zip(slots, jobs, delivered, strict=True):
            need(row["case"] == job[0] and row["request"] == digest(job[1].encode()))
            offer = validate(row)
            seq = history[b, arm]
            old = drafts([program(v) for v in seq])[-1]
            new = offer or old
            changed = [k for k in LEVERS if old.export()[k] != new.export()[k]]
            seq.append(row["rule"])
            submissions.append(
                dict(
                    block=b,
                    arm=arm,
                    generation=g,
                    case=row["case"],
                    status=row["status"],
                    draft=new.export(),
                    changed=changed,
                    proposal=row["rule"],
                )
            )
            rows.append(row)
    return feedback_log, dict(logs=submissions, accounting=accounting(rows))


def exceptions(folder):
    result = []
    for row in lines(folder / FILES[0]):
        if row["status"] == "valid":
            continue
        raw = (folder / "private" / (row["case"] + ".json")).read_bytes()
        need(digest(raw) == row["receipt_digest"])
        data = json.loads(raw)
        tags = []
        if row["status"] == "invalid_expression":
            values = json.loads(data["raw"])
            if values["aim"].strip() not in AIMS:
                tags.append("aim")
            if values["lever"].strip() not in LEVERS:
                tags.append("lever")
            for k in LEVERS:
                demo = {name: "0" for name in LEVERS}
                demo[k] = values[k]
                try:
                    Program.decode(demo)
                except (ValueError, KeyError, TypeError, RecursionError) as exc:
                    tags.append(
                        k
                        + (
                            "-size"
                            if str(exc) == "Expression exceeds depth or size limit"
                            else "-syntax"
                        )
                    )
            need(tags)
        result.append(
            dict(
                case=row["case"],
                status=row["status"],
                issues=row["issues"],
                tags=tags,
                digest=row["receipt_digest"],
                usage=row["usage"],
            )
        )
    return result


def closed():
    need(not any(p.exists() for p in (*OUTPUT[1:], HERE / ARCHIVE)))
    need(not any((HERE / name).exists() for name in FILES))


def freeze():
    closed()
    need(not RESERVED.exists() and not METHOD.exists())
    prepare()
    check_environment()
    write(METHOD, settings())
    print("writing", identity())


def dispatch(key):
    closed()
    need(key == identity())
    meter = check_environment()
    waves = prepare()
    with Session(RESERVED, key) as session, provenance.annotate(adapter, meter):

        def send(jobs):
            closed()
            need(key == identity())
            return session.send(adapter, meter, jobs)

        exposures, result = experiment(send, waves)
        retain(RESERVED / FILES[2], exposures)
        retain(RESERVED / FILES[3], result)
        retain(RESERVED / FILES[4], exceptions(RESERVED))
        need(key == identity())
        adapter.accounting(RESERVED / FILES[0])
        retain(RESERVED / ARCHIVE, dict(method=key, outputs=signature_local(RESERVED)))
        print("batch chain", session.finish(), "advance", result["accounting"]["advance"], flush=True)


def signature_local(folder):
    need(not any((folder / n).is_symlink() for n in (*FILES, ARCHIVE)))
    return {n: digest((folder / n).read_bytes()) for n in FILES}


def trace(rows, events):
    need(len(rows) == CASES and len(events) == 2 * CASES)
    for k, row in enumerate(rows):
        first = 6 * (k // 3) + k % 3
        before, after = events[first], events[first + 3]
        need(before["event"] == "reserved" and after["event"] == row["status"])
        need(before["name"] == after["name"] == row["case"])
        need(before["prompt_digest"] == row["request"] and after["digest"] == digest(pack(row)))
        need(datetime.fromisoformat(before["utc"]) <= datetime.fromisoformat(after["utc"]))


def verify(folder=HERE):
    key = identity()
    need((folder / ARCHIVE).read_bytes() == pack(dict(method=key, outputs=signature_local(folder))))
    rows, events = (lines(folder / n) for n in FILES[:2])
    trace(rows, events)
    stream = iter(rows)
    hist, facts = experiment(lambda jobs: [next(stream) for _ in jobs], prepare())
    need(next(stream, None) is None)
    need(
        pack(hist) == (folder / FILES[2]).read_bytes()
        and pack(facts) == (folder / FILES[3]).read_bytes()
    )
    failures = json.loads((folder / FILES[4]).read_bytes())
    bad = [r for r in rows if r["status"] != "valid"]
    for e, row in zip(failures, bad, strict=True):
        need(
            e["case"] == row["case"]
            and e["digest"] == row["receipt_digest"]
            and e["issues"] == row["issues"]
            and e["status"] == row["status"]
            and e["usage"] == row["usage"]
        )
    return facts


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--freeze"]:
        freeze()
    elif len(args) == 2 and args[0] == "--author":
        dispatch(args[1])
    elif args == ["--verify"]:
        print(verify()["accounting"])
    elif args == ["--private"]:
        print(verify(RESERVED)["accounting"])
    else:
        raise ValueError("Use --freeze, --author with digest, --verify or --private")
