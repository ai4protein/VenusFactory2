"""Build the feedback before each offer and keep drafts distinct from deployment."""
from collections import Counter
import json
import sys

from folds import HERE, ROOT, ARCHIVE, Selector, digest, need, pack, save
from pathways import INITIAL, Version, export, version
from reports import environment, history
from gate_screen import OUT, compute
from menu import ARMS
from authors import adapter, provenance

FIELDS = ("review_install", "review_restore", "gate_install", "gate_restore", "prediction")
METRICS = ("loss", "missed", "install", "restore")
OLD = ARCHIVE.parent / "reviewer-transfer" / "release.lock"
OLD_PIN = "20e87790e021881fe820f9623fa4f5a4e2074d76f6019a9729dd45bc8a487fba"
FILES = ("requests.jsonl", "attempts.jsonl", "feedback.json", "proposals.json")
PUBLISHED = HERE / "archive.lock"
RESERVED = HERE.parents[3] / "reviewer-upgrade-writers"
METHOD = ("design.md", "analysis.md", "authoring.md", "gate_screen.py", "folds.py",
          "check_folds.py", "folds.json", "qualification.json", "pathways.py", "reports.py",
          "batch_log.py", "revise.py", "block_limits.py", "prompt.txt")


def signature():
    prior = OLD.read_bytes()
    need(digest(prior) == OLD_PIN)
    for name, pin in json.loads(prior).items():
        need(digest((ROOT / name).read_bytes()) == pin)
    files = [HERE/name for name in METHOD]
    files.extend([OLD, ROOT / "src/agent/scientist/evidence_lab/review_signal.py"])
    return digest(pack({p.relative_to(ROOT).as_posix():digest(p.read_bytes()) for p in files}))


def parse(fields):
    need(set(fields) == set(FIELDS) and fields["prediction"].strip() in METRICS)
    def rule(name):
        return Selector.decode({k: fields[name+"_"+k] for k in ("install", "restore")})
    v = Version(rule("review"), rule("gate"))
    return {"pair": export(v), "prediction":fields["prediction"].strip()}


def request(draft, reports):
    prefix = (HERE/"prompt.txt").read_text("ascii")
    return prefix + pack(dict(draft=export(draft), reports=reports)).decode()


def eligible(rows):
    result = {}
    need(len(rows) == len({r["case"] for r in rows}) == 96)
    for name in ("all", *ARMS):
        items = [r for r in rows if name == "all" or f"-{name}-" in r["case"]]
        need(len(items) == (96 if name == "all" else 32))
        valid = Counter(r["case"].split("-")[-1] for r in items if r["status"] == "valid")
        usage = {}
        for k in adapter.COUNTS:
            values = [r["usage"][k] for r in items]
            need(all(x is None or type(x) is int and x >= 0 for x in values))
            usage[k] = None if None in values else sum(values)
        result[name] = dict(n=len(items), valid=sum(valid.values()), by_generation=dict(valid),
                            usage=usage, statuses=dict(Counter(r["status"] for r in items)),
                            reconnects=sum(r["reconnections"] for r in items),
                            sources=dict(Counter(r["total_source"] for r in items)),
                            echoes=[sum(int(r[k]) for r in items)
                                    for k in ("observed_model", "observed_effort")])
    ok = all(result[a]["valid"] >= 24 and all(result[a]["by_generation"].get(str(i), 0) >= 4
                                               for i in range(1, 5)) for a in ARMS)
    totals = result["all"]["usage"]
    return dict(advance=ok and None not in (totals["input_tokens"], totals["output_tokens"],
                                             totals["total_tokens"]), counts=result)


def run(send, env):
    probes, panels, outcomes = env
    keys = [(i, a) for i in range(8) for a in ARMS]
    drafts = dict.fromkeys(keys, INITIAL)
    submissions = {k: [] for k in keys}
    reports = {k: [] for k in keys}
    feedback, logs, rows = [], [], []
    for g in range(4):
        for i in range(8):
            order = [(i, ARMS[(i+g+j) % 3]) for j in range(3)]
            jobs = []
            for key in order:
                _, arm = key
                present = arm != "absent"
                latest = history(probes, panels[g], outcomes[g][int(arm=="reassigned")],
                                 drafts[key], submissions[key]) if present else None
                reports[key].append(latest)
                text = request(drafts[key], reports[key])
                case = f"upgrade-{i}-{arm}-{g+1}"
                jobs.append((case, text, FIELDS, parse))
                feedback.append(dict(case=case, wave=g+1, summary=latest, request=digest(text.encode()),
                                     displayed=digest(pack(reports[key]))))
            received = send(jobs)
            need(len(received) == len(jobs))
            for key, job, row in zip(order, jobs, received, strict=True):
                need(job[0] == row["case"] and digest(job[1].encode()) == row["request"])
                need(row["requested"] == "gpt-6.3-astra" and row["effort"] == "ultra")
                need(not adapter.SERIOUS.intersection(row["issues"]))
                provenance.check(row["usage"], row["total_source"])
                need(row["status"] in ("valid", "invalid_expression", "failed_delivery"))
                valid = row["status"] == "valid"
                need(valid == (row["rule"] is not None))
                before = drafts[key]
                offer = None
                if valid:
                    need(row["rule"]["prediction"] in METRICS)
                    offer = version(row["rule"]["pair"])
                    need(export(offer) == row["rule"]["pair"])
                    drafts[key] = offer
                submissions[key].append(offer)
                rows.append(row)
                logs.append(dict(case=row["case"], block=i, arm=key[1], generation=g+1,
                                 status=row["status"], draft=export(drafts[key]),
                                 changed_gate=before.gate != drafts[key].gate,
                                 changed_review=before.review != drafts[key].review))
    return feedback, dict(logs=logs, accounting=eligible(rows))


def qualified():
    facts = compute()
    need(pack(facts) == OUT.read_bytes() and facts["advance"])
    return environment()


def lock(root, name, obj):
    path = root/name
    if not path.exists():
        save(path, obj)
    need(not path.is_symlink() and path.read_bytes() == pack(obj))


def dispatch(method):
    from batch_log import Session
    need(method == signature() and not PUBLISHED.exists())
    meter = adapter.runtime()
    env = qualified()
    with Session(RESERVED, method) as ledger, provenance.annotate(adapter, meter):
        def send(jobs):
            need(method == signature())
            return ledger.send(adapter, meter, jobs)
        feedback, result = run(send, env)
        lock(RESERVED, "feedback.json", feedback)
        lock(RESERVED, "proposals.json", result)
        adapter.accounting(RESERVED/"requests.jsonl")
        need(method == signature())
        lock(RESERVED, "archive.lock", dict(method=method,
              outputs={k:digest((RESERVED/k).read_bytes()) for k in FILES}))
        print("batch seal", ledger.finish(), flush=True)
        print("advance", result["accounting"]["advance"], flush=True)


def verify(folder=HERE):
    frozen = json.loads((folder/"archive.lock").read_bytes())
    need(frozen["method"] == signature())
    data = {name:(folder/name).read_bytes() for name in FILES}
    need(frozen["outputs"] == {k:digest(v) for k, v in data.items()})
    rows, events = [list(map(json.loads, data[k].splitlines())) for k in FILES[:2]]
    need(len(rows) == 96 and len(events) == 192)
    for j, row in enumerate(rows):
        idx = 6*(j//3)+j%3
        first, last = events[idx], events[idx+3]
        need(first["name"] == row["case"] == last["name"])
        need(first["event"] == "reserved" and last["event"] == row["status"])
        need(first["prompt_digest"] == row["request"] and last["digest"] == digest(adapter.wire(row)))
    stream = iter(rows)
    reports, answer = run(lambda jobs: [next(stream) for _ in jobs], qualified())
    need(next(stream, None) is None and pack(reports) == data["feedback.json"])
    need(pack(answer) == data["proposals.json"])
    return answer


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        print(verify()["accounting"])
    elif sys.argv[1:] == ["--local-check"]:
        print(verify(RESERVED)["accounting"])
    else:
        need(len(sys.argv) == 3 and sys.argv[1] == "--author")
        dispatch(sys.argv[2])
