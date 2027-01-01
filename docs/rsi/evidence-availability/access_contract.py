"""Bind the writing, replay and delivery code to one prospectively authorized schedule."""
from pathlib import Path
import sys

import availability as a
from availability import HERE, PREVIOUS, document, home, need, pack, put, read, sha
import access_schema as schema

LEGACY = "1cabe85cc13011d4bda2ffd9db51a7a5f3f920163b4e5e56c7d8982fdbd5b7d0"
LOCK = HERE / "writing.lock"
TRIAL = HERE / "practice.json"
AUDIT = HERE / "opportunities.json"
ENGINE = HERE.parents[2] / "src" / "agent" / "scientist" / "evidence_lab"
FILES = ("QUESTION.md", "ALLOCATION.md", "ENROLLMENT.md", "FORECASTS.md", "COMPARISONS.md", "PROGRAMS.md",
         "SAMPLE.md", "OPPORTUNITIES.md", "writer.md", "BUDGET.md", "availability.py", "pages.py", "access_records.py", "access_admission.py",
         "verify_journals.py", "access_forecast.py", "verify_forecasts.py", "access_opportunities.py",
         "access_writer.py", "access_oracle.py", "verify_access_writer.py", "test_access_writer.py",
         "test_access_oracle.py", "access_schema.py", "access_contract.py", "access_packets.py",
         "access_dispatch.py", "access_charges.py", "test_access_delivery.py", "practice_access.py",
         "test_access_charges.py", "test_access_packets.py")
STRATEGY = ("audit_policy.py", "forecast_review.py", "forecast_trajectory.py")
BORROW = ("issue_edits.py", "edit_design.py", "archive_client.py")
sys.path.insert(0, str(PREVIOUS))
try:
    import edit_design as prior
finally:
    sys.path.pop(0)
need(Path(prior.__file__).resolve() == PREVIOUS / "edit_design.py")
need(prior.HERE == PREVIOUS and a.CLIENT == "eae49e3e5a69d678f7909489ba1cd031a679b79fd8ec0300fde8e6d1e2f43844")


def sources():
    old = document(PREVIOUS / "editing.lock", LEGACY)
    for f in BORROW:
        read(PREVIOUS/f, old["code"][f])
    runtime_files, runtime, restrictions = prior.inherited_files()
    need(runtime_files == old["sources"] and runtime == old["runtime"] and restrictions == old["restricted"])
    need(old["previous"] == prior.PLAN and old["six"] == prior.SIX)
    need(old["requested"] == prior.MODEL == "gpt-6.3-astra" and old["effort"] == prior.EFFORT == "ultra")
    need(old["time_limit"] == 1200 and old["input_bytes"] == 24000 and old["reply_chars"] == 8000)
    files = {f: sha(read(HERE/f)) for f in FILES}
    code = {f: sha(read(ENGINE/f)) for f in STRATEGY}
    return dict(previous=LEGACY, files=files, strategy=code, runtime=runtime, restricted=restrictions)


def inspect(pin):
    report = document(AUDIT, pin)
    need(report["sufficient"] is True and not report["unmet"])
    test = document(HERE/"teaching.lock", report["protocol"])
    need(test["threshold"] == 1000 and test["roles"] == ["fit", "wave1", "wave2", "wave3", "wave4"])
    for kind, folder in (("code", ENGINE), ("files", HERE)):
        for item, value in test[kind].items():
            need(Path(item).name == item)
            read(folder/item, value)
    membership = document(HERE/"inventory.json", test["assignment"])
    need(membership["sample"]["sufficient"] is True and membership["sample"]["missing"] == [])
    sizes = membership["sample"]["sizes"]
    for k in test["roles"]:
        counts = report["support"][k]
        need(len(counts) == 2 and min(counts) >= (32 if k == "fit" else 8) and sum(counts) == 8*sizes[k])
    for key in ("harmful_install", "beneficial_install", "harmful_return", "beneficial_return"):
        seen = [report["reviews"][k]["journals"][key] for k in test["roles"][1:]]
        need(sum(seen) >= 6 and sum(z > 0 for z in seen) >= 2)
    return {k: sizes[k] for k in test["roles"]}


def protocol(pin, trial):
    seen = document(TRIAL, trial)
    files = sources()
    need(seen["inputs"] == files and seen["articles"] == seen["calls"] == 0 and seen["synthetic"] is True)
    need(seen["packets"] == seen["replayed"] == seen["processed"] == schema.COUNT)
    sizes = inspect(pin)
    return dict(inputs=files, audit=pin, practice=trial, groups=sizes, writers=12,
                order=[schema.groups(i) for i in schema.ROUNDS], slots=schema.COUNT, batch=3,
                requested=prior.MODEL, effort=prior.EFFORT, seconds=1200, input_bytes=24000, reply_chars=8000)


def locked(token):
    value = document(LOCK, token)
    need(value == protocol(value["audit"], value["practice"]))
    return value


def root(g):
    need(type(g) is int and g in schema.ROUNDS)
    return home()/f"coverage_g{g}"


def packet(g):
    return home()/f"packet_g{g}.json"


def files(g):
    need(type(g) is int and g in schema.ROUNDS)
    return [HERE / f"{s}_g{g}.{e}" for s, e in (("packet", "lock"), ("charges", "json"),
                                               ("delivery", "lock"), ("verified", "lock"))]


def clear(g):
    for i in schema.ROUNDS[g-1:]:
        need(not root(i).exists() and not packet(i).exists())
        need(all(not f.exists() for f in files(i)))
    need(not (HERE/"assessment.lock").exists())


def run(args):
    need(len(args) == 3 and args[0] in ("--record", "--check"))
    if args[0] == "--record":
        clear(1)
    print("commitment", put(LOCK, pack(protocol(*args[1:])), args[0] == "--record"))


if __name__ == "__main__":
    run(sys.argv[1:])
