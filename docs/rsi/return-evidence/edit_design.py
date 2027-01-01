"""Bind the documents, anonymous selector exercise, inherited client and two complete rounds."""
from collections import Counter
from itertools import combinations
import sys

from archive_client import HERE, document, home, need, pack, put, read, sha

PREV = HERE.parent / "curation-adaptation"
COMMON = HERE.parent / "common-edit"
PLAN = "fb7cbbc2c823bc6cb8ac689297cdf68880e627b7560ec4c9f5f6f8def4dfabb0"
SIX = "0ec3e0b3219b287df09abfa9eaad463191a0f9361ac92cc7715669c43c41a7db"
MODEL, EFFORT = "gpt-6.3-astra", "ultra"
ARMS = ("initial", "shared", "paired2", "paired3", "paired4", "paired5", "displaced5", "withheld5", "regret")
STAGES = ("one", "two")
DRAFTS = 108
LOCK = HERE / "editing.lock"
CODE = ("WRITING.md", "SELECTION.md", "writer.md", "archive_client.py", "select_evidence.py", "full_wave.py",
        "replay_wave.py", "teach_intake.py", "round_schedule.py", "test_round_schedule.py", "message_sets.py",
        "edit_design.py", "test_message_sets.py", "issue_edits.py", "check_transport.py", "meter_reader.py",
        "test_meter_reader.py", "exercise_edits.py", "SCORING.md")
ANALYSIS = ("edit_contrasts.py", "edit_statistics.py", "read_statistics.py", "edit_choices.py", "read_choices.py",
            "decision_quality.py", "read_quality.py")
INHERITED = ("EDITS.md", "OUTCOMES.md", "WRITING.md", "edit_schedule.py", "match_editors.py", *ANALYSIS)


def schedule(phase):
    """Second enumeration in unsorted coordinates. No state from the message generator."""
    edit = STAGES.index(phase) + 1

    def order(domain, item):
        return sha(pack(["common-edit-2026-a", domain, edit, item]))

    blocks = sorted(range(12), key=lambda i: order("write_order", i))
    arms = sorted(ARMS, key=lambda k: order("condition_order", k))
    result = []
    visits = {arm: {} for arm in ARMS}
    for i, block in enumerate(blocks):
        slots = {}
        for k, arm in enumerate(arms):
            a, b = divmod(k, 3)
            v = [a, b, a + b, a - b]
            r, s = [(0, 1), (1, 0), (2, 3), (3, 2)][i // 3]
            row, col = (v[r] + i) % 3, (v[s] + i) % 3
            need((row, col) not in slots)
            visits[arm][block] = row, col
            slots[row, col] = f"rev27-{block:02}-{arm}-{edit}"
        result.extend([[slots[row, col] for col in range(3)] for row in range(3)])
    need(len(result) == 36 and len({k for row in result for k in row}) == DRAFTS)
    for field in (0, 1):
        for x in ARMS:
            need(Counter(q[field] for q in visits[x].values()) == {0: 4, 1: 4, 2: 4})
        for a, b in combinations(ARMS, 2):
            need(sum(visits[a][k][field] == visits[b][k][field] for k in range(12)) == 3)
    return result


def inherited_files():
    writers = document(PREV / "writers.lock", PLAN)
    six = document(PREV / "six_slots.lock", SIX)
    need(six["plan"] == PLAN and six["client_hash"] == sha(pack(six["arguments"])))
    files = dict(writers["files"])
    for rel, pin in six["files"].items():
        need(files.setdefault(rel, pin) == pin)
    for name in ("verify_usage.py", "verify_clients.py", "client_review.py", "restricted_delivery.py"):
        rel = (PREV / name).relative_to(HERE.parents[2]).as_posix()
        need(files.setdefault(rel, sha(read(PREV / name))) == sha(read(PREV / name)))
    for rel, pin in files.items():
        path = HERE.parents[2] / rel
        need(path.is_relative_to(HERE.parents[2]) and ".." not in path.parts)
        read(path, pin)
    settings = document(PREV / "runtime.json", writers["runtime"])
    need(settings["requested"] == MODEL and settings["effort"] == EFFORT)
    need(settings["executable"] == six["binary"] and settings["schema"] == writers["fields"])
    return files, writers["runtime"], six["client_hash"]


def spec(selection, demonstration):
    check = document(HERE / "comparisons.json", selection)
    need(check["passed"] is True and check["unmet"] == [] and len(check["experience"]) == 108)
    training = document(HERE / "selectors.lock", check["lock"])
    visible = document(HERE / "training.json", training["training"])
    need(visible["eligible"] is True and visible["unmet"] == [])
    need(document(PREV / "authoring.lock", training["authors"])["plan"] == PLAN)
    need(document(PREV / "delivery.lock", training["delivery"])["phase"] == SIX)
    practice = document(HERE / "exercise.json", demonstration)
    need(practice["mock"] is True and practice["calls"] == 0 and practice["articles"] == 0)
    need(practice["messages"] == 216 and practice["equal"] is True and practice["independent"] is True)
    files, version, command = inherited_files()
    fixed = {k: sha(read(HERE / k)) for k in CODE}
    shared = {k: sha(read(COMMON / k)) for k in INHERITED}
    need(practice["source"] == fixed and practice["inherited"] == shared)
    return dict(selection=selection, exercise=demonstration, previous=PLAN, six=SIX, sources=files,
                runtime=version, restricted=command, inherited=shared, code=fixed,
                order={k: schedule(k) for k in STAGES}, time_limit=1200, input_bytes=24000, reply_chars=8000,
                requested=MODEL, effort=EFFORT, count=216, per_edit=DRAFTS, per_batch=3)


def approved(key):
    record = document(LOCK, key)
    need(pack(record) == pack(spec(record["selection"], record["exercise"])))
    return record


def run(args):
    need(len(args) == 3 and args[0] in ("--plan", "--check"))
    if args[0] == "--plan":
        need(not any((HERE / f"messages_{k}.lock").exists() for k in STAGES))
        need(not any((home() / f"authors_{k}").exists() for k in STAGES))
    print("writing commitment", put(LOCK, pack(spec(*args[1:])), args[0] == "--plan"))


if __name__ == "__main__":
    run(sys.argv[1:])
