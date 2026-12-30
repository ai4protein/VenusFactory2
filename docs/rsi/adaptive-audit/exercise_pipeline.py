"""Exercise private and public replay using an isolated, artificial population."""
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
from unittest.mock import patch

MARKER = b"Artificial fixture. No original records or actual client requests. Not a scientific result.\n"
STEPS = (
    ("early_release.py", "--open-teaching", "rebuilt.json"),
    ("early_release.py", "--check", "rebuilt.json"),
    ("write_run.py", "--plan", ""),
    ("exercise_pipeline.py", "simulate", ""),
    ("writer_review.py", "--publish", "writing.lock"),
    ("writer_review.py", "--private", "writer_archive.lock"),
    ("writer_review.py", "--public", "writer_archive.lock"),
    ("decision_flow.py", "--plan", "writer_archive.lock"),
    ("decision_flow.py", "--support", "decisions.lock"),
    ("decision_flow.py", "--choose", "support.lock"),
    ("decision_flow.py", "--repeat", "actions.lock"),
    ("decision_flow.py", "--verify", "repeat.lock"),
    ("hybrid_decisions.py", "--prepare", "verified.lock"),
    ("hybrid_decisions.py", "--independent", "hybrids.lock"),
    ("decision_flow.py", "--open", "verified.lock"),
    ("outcome_analysis.py", "--compute", "endpoint.lock"),
    ("outcome_analysis.py", "--replay", "effects.lock"),
    ("outcome_analysis.py", "--check", "effects.lock"),
    ("mechanism_tables.py", "--write", "effects.lock"),
    ("mechanism_tables.py", "--check", "mechanisms.lock"),
)


def check(ok):
    if not ok:
        raise ValueError("invalid synthetic exercise")


def duplicate(source, output):
    root = source.parents[2]
    files = list(source.glob("*.py")) + list(source.glob("*.md"))
    files.extend(source / f for f in (
        "assignment.lock", "eligibility.lock", "extension.lock", "pooled_screen.lock",
        "pooled_assignment.lock", "pooled_questions.lock", "instructions.txt",
        "version_probe.txt", "synthetic.json", "rehearsal.json"))
    files.append(root / "tests/rsi/test_audit_policy.py")
    files.extend((root / "src/agent/scientist/evidence_lab").glob("*.py"))
    for folder in source.parent.iterdir():
        if folder.is_dir() and folder != source:
            files.extend(folder.glob("*.py"))
    for item in files:
        check(item.resolve() == item and item.is_file())
        target = output / item.relative_to(root)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as h:
            h.write(item.read_bytes().replace(b"\r\n", b"\n"))
    return output / source.relative_to(root)


def exercise(folder):
    import numpy as np
    source = Path(__file__).resolve().parent
    check(np.__version__ == "2.5.5" and not (source / "SYNTHETIC.txt").exists())
    check(re.fullmatch("synthetic-audit22-[A-Za-z0-9_-]+", folder.name))
    check(not folder.is_relative_to(source.parents[2]))
    folder.mkdir(mode=0o700)
    (folder / "literature-audit22").mkdir(mode=0o700)
    target = duplicate(source, folder / "fixture")
    (target / "SYNTHETIC.txt").write_bytes(MARKER)
    env = {k: os.environ[k] for k in ("PATH", "WINDIR", "SYSTEMROOT", "TEMP", "TMP") if k in os.environ}
    env.update(PYTHONPATH=str(Path(np.__file__).resolve().parents[1]),
               OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", PYTHONUTF8="1")
    for k, (script, flag, before) in enumerate((("exercise_pipeline.py", "create", ""), *STEPS)):
        args = [sys.executable, "-B", "-S", "-W", "error", "-u", script, flag]
        if before:
            args.append(sha256((target / before).read_bytes()).hexdigest())
        print(k, script, flag, flush=True)
        with (folder / f"phase_{k:02}.log").open("xb") as log:
            subprocess.run(args, cwd=target, check=True, env=env, stdin=subprocess.DEVNULL,
                           stdout=log, stderr=subprocess.STDOUT)
    checks = json.loads((target / "usage.json").read_bytes())["overall"]
    check(checks["statuses"] == {"valid": 135, "invalid_expression": 14, "failed_delivery": 7})
    final = (target / "effects.lock").read_bytes()
    check(json.loads(final)["observations"] == 1152)
    print("artificial data only", sha256(final).hexdigest(), flush=True)


if not __debug__:
    raise RuntimeError("exercise requires assertions")
if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "--exercise":
    exercise(Path(sys.argv[2]).resolve())
    sys.exit(0)
if __name__ != "__main__":
    raise RuntimeError("use the fixture entry point")

ROOT = Path.cwd()
check(ROOT == Path(__file__).resolve().parent and ROOT.name == "adaptive-audit")
check(ROOT.parents[3].name.startswith("synthetic-audit22-"))
check((ROOT / "SYNTHETIC.txt").read_bytes() == MARKER)


def offline(event, args):
    denied = {"socket.connect", "socket.getaddrinfo", "subprocess.Popen", "os.system",
              "os.exec", "os.posix_spawn"}
    if event in denied:
        raise PermissionError("synthetic fixture, no dispatch")


def create():
    import numeric_questions as q
    import pooled_assignment as a
    import capacity as k
    import paper_access as access
    import local_client as cli
    from transport import pack, write, digest
    from test_capacity import group

    assert q.ROOT == a.ROOT == k.ROOT == ROOT
    cells = [group("fixture"+str(i), i*36, 36 if i < 40 else 0, 0 if i < 40 else 36, i % 3 == 0)
             for i in range(136)]
    spec = a.measure(cells, dict(flow=dict(eligible=136*36), simulation=True))
    write(a.CAPACITY, spec)
    index, label = a.choose(spec["alternatives"])
    plan = spec["alternatives"][index]
    assert label == "exploratory" and plan["papers"] == 36
    found, _ = k.sample(cells, 36, 40)
    assignment = dict(plan=digest(a.LOCK.read_bytes()), capacity=digest(pack(spec)),
                      index=index, mode=label, design=plan, rows=a.place(found), synthetic=True)
    write(a.ROSTER, assignment)
    a.public()
    generator = random.Random(20261230)
    vocab = ("paper", "cover", "journal", "date", "title", "type", "data", "archive")
    words = [v+str(i) for v in vocab for i in range(12)]
    records = {}
    for i in range(136*36):
        doc = generator.choices(words, k=generator.randint(4, 20))
        q1 = generator.choices(doc, k=generator.randint(0, 4)) + generator.choices(words, k=3)
        q2 = generator.choices(doc, k=generator.randint(0, 1)) + generator.choices(words, k=4)
        records[i] = (doc, [q1, q2])

    def artificial_salt(n):
        return format(generator.getrandbits(n*8), "064x")

    with patch.object(q, "projected", return_value=records), \
            patch.object(q.secrets, "token_hex", side_effect=artificial_salt):
        q.process(False)
        q.process(True)
    write(access.LAUNCH, dict(cli="codex-cli 0.test", executable=access.fp(ROOT/"SYNTHETIC.txt"),
                              probes=3, turns=0, requested=cli.MODEL, effort=cli.EFFORT,
                              arguments=list(cli.COMMAND), schema=list(cli.p.FIELDS),
                              imported=access.fixed(cli.DEPS), synthetic=True))
    print("synthetic only", label, len(records))


def simulate():
    import local_client as c
    import paper_access as a
    import write_run as driver
    import request_log as log
    from test_local_client import turn_result
    from test_batch_walk import random_rule
    from transport import digest

    class Offline:
        def __init__(self):
            self.allowed = set()
            self.started = set()
            self.exe = ROOT/"SYNTHETIC.txt"

        def start_batch(self, keys):
            assert not self.allowed and not self.started.intersection(keys)
            self.allowed = set(keys)

        def issue(self, meter, item):
            job, prompt = item
            assert job.key in self.allowed and job.key not in self.started
            self.started.add(job.key)
            seq = ids[job.key]
            fake = random_rule(4000+seq).export()
            if seq % 11 == 0:
                fake["rank"] = "INVALID"
            if seq % 23 == 0:
                fake["extra"] = "extra"
            receipt, _, _, _ = turn_result(meter, json.dumps(fake), billed=(seq % 2 == 0))
            receipt.update(id=job.key, prompt=prompt, prompt_sha256=digest(prompt.encode()), synthetic=True)
            meter.delivery._save(c.destination(job), receipt)

    meter = c.runtime()
    gate = Offline()
    ids = {job.key: i for i, job in enumerate(j for batch in c.book.batches() for j in batch)}
    assert a.ROOT == ROOT
    src = [*log.environment(), a.WRITING, gate.exe]
    sys.addaudithook(a.guard(src, folder=a.AUTHOR))
    driver.blocked()
    key = a.fp(a.WRITING)
    state = log.locked(key)
    driver.launch(meter, gate, state, key, False)
    assert len(gate.started) == 156


sys.addaudithook(offline)
if sys.argv[1:] == ["create"]:
    create()
elif sys.argv[1:] == ["simulate"]:
    simulate()
else:
    raise ValueError("simulation mode")
