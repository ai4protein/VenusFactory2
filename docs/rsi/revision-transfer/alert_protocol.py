"""Bind the offline evaluation to its admission record, rehearsal and restricted client."""
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from source import AREA, REPO, SUBJECTS, require, encoded, sha
from study_runtime import editions as e, CODE, SERIES
import first_frame
import intake_readback
import routing
import plan as previous


INHERITED = "21b813f1902144f1773654ec9c4be3096d0c6d3c2f985d2b391279853e22a4b0"
LOCK = AREA/"design.lock"
PRACTICE = AREA/"simulation_followup.json"
PRIOR = "1649d038c03788a3ecb60ffadafff766c1e2890582874d10facfc73fc8defa27"
STOPPED = "d901310b129386c3c0bf6f9748d29bba9b4069d65390516741a3893201b23284"
FILES = (
    "SAMPLING.md", "PRIOR.md", "ADMISSION.md", "HYPOTHESES.md", "WRITING.md", "writer.md",
    "source.py", "receipts.py", "identity.py", "schema.py", "split_check.py", "screen.py",
    "calendar_roles.py", "study_runtime.py", "baselines.py", "matched_values.py", "crosschecks.py",
    "routing.py", "prompt_rules.py", "trial_packs.py", "alert_protocol.py", "issue.py", "usage.py",
    "balance.py", "test_source.py", "test_identity.py", "test_baselines.py", "test_packs.py",
    "test_routing.py", "test_delivery.py", "first_frame.py", "first_collection.json", "first_frame.json",
    "alias_bridge.py", "collection_audit.py", "test_alias_bridge.py", "test_collection_audit.py",
    "intake_readback.py", "test_intake_readback.py", "history.json", "prior_stop.json",
    "test_intake_flow.py", "prepare.py", "inherited.json",
)


def home():
    return e.private("VF2_TRANSFER_CACHE")


def sources():
    require(previous.HERE == SERIES and e.ROOT == REPO)
    first_frame.verify(e.document(AREA/"first_collection.json", first_frame.COLLECTION),
                       e.document(AREA/"first_frame.json", STOPPED))
    state = e.document(AREA/"prior_stop.json", PRIOR)
    require(state["status"] == "stopped before fitting" and state["requests"] == state["scored"] == 0)
    history = e.document(AREA/"history.json", "374524a6cd258dabce4ee01821b67cc316d0aa5d4064525017eb65e050a8a83a")
    require([r["record"] for r in history["excluded"]] == [STOPPED, PRIOR])
    require(len(set(history["all_sources"])) == 24)
    base = previous.locked(INHERITED)
    require((base["requested"], base["effort"]) == ("gpt-6.3-astra", "ultra"))
    require((base["batch"], base["seconds"], base["input_bytes"], base["reply_chars"])
            == (3, 1200, 24000, 8000))
    dependencies = base["inputs"]
    names = [*(AREA/f for f in FILES), CODE/"forecast_feedback.py",
             REPO/"tests/rsi/test_review_forecast_feedback.py"]
    return dict(files=e.ledger(names), inherited=INHERITED, runtime=dependencies["runtime"],
                restricted=dependencies["restricted"])


def admission(pin):
    report = e.document(AREA/"admission.json", routing.digest(pin))
    require(report["admitted"] is True and report["failures"] == [])
    require(report["method"] == sha(e.read(AREA/"ADMISSION.md")))
    split = e.document(AREA/"partitions.json", report["partition"])
    require(set(split["contents"]) == {"teaching.local", "support.local", "targets.local"})
    for key in split["contents"].values():
        routing.digest(key)
    selection = e.document(AREA/"eligibility.json", split["eligibility"])
    for name, digest in selection["methods"].items():
        require(Path(name).name == name)
        e.read(AREA/name, digest)
    hits = selection["linkage"]["hits"]
    require(len(hits) == 24 and {"window", "matched"} <= hits.keys())
    allocation = selection["allocation"]
    require(allocation["sufficient"] is True and allocation["failures"] == [])
    sizes = [allocation["fit"], allocation["bank"], *allocation["teaching"]]
    require(sizes[0] >= 60 and sizes[1] >= 30 and len(sizes) == 6)
    require(all(40 <= n <= 64 for n in sizes[2:]))
    for domain in SUBJECTS:
        sample = allocation["evaluation"][domain]
        require(sample["targets"] >= 230 and sample["unfilled"] == 0)
        require(len(sample["months"]) >= 24 and sample["groups"] >= 60)
        require(sample["observations"] == 4*sample["groups"])
    for i, (row, n) in enumerate(zip(report["events"], sizes, strict=True)):
        require(len(row) == 2 and sum(row) == n and min(row) >= (16 if i == 0 else 0 if i == 1 else 6))
    opportunities = report["counts"]
    require(len(opportunities) == 4)
    for kind in ("install_benefit", "install_harm", "return_benefit", "return_harm"):
        counts = [v[kind] for v in opportunities]
        require(sum(counts) >= 12 and sum(n > 0 for n in counts) >= 3)
    for kind in ("install_mistake", "return_mistake", "keep_mistake"):
        require(sum(v[kind] for v in opportunities) > 0)
    return report["partition"]


def protocol(trial, entry):
    partition = admission(entry)
    collection = sha(e.read(AREA/"collection.json"))
    intake_readback.audit(collection, e.document(AREA/"partitions.json", partition)["eligibility"])
    demo = e.document(PRACTICE, routing.digest(trial))
    pins = sources()
    require(pins == demo["sources"] and demo["synthetic"] is True and demo["requests"] == 0)
    require(demo["verified"] == demo["generated"] == routing.COUNT)
    order = [routing.groups(g) for g in routing.ROUNDS]
    sizes = [len(stage)*3 for stage in order]
    require(sizes == [9, 36, 36, 36, 36] and sum(sizes) == 153 == routing.COUNT)
    require([v["assignments"] for v in demo["waves"]] == sizes)
    return dict(inputs=pins, admission=entry, partition=partition, practice=trial, order=order,
                collection=collection,
                blocks=routing.BLOCKS, slots=routing.COUNT, requested="gpt-6.3-astra",
                effort="ultra", seconds=1200, batch=3, input_bytes=24000, reply_chars=8000)


def locked(token):
    actual = e.document(LOCK, routing.digest(token))
    require(actual == protocol(actual["practice"], actual["admission"]), "study inputs changed")
    return actual


def files(g):
    routing.arms(g)
    return tuple(AREA/f"{name}_g{g}.{kind}" for name, kind in (
        ("packet", "lock"), ("charges", "json"), ("delivery", "lock"), ("verified", "lock"),
    ))


def root(g):
    routing.arms(g)
    return home()/f"alert_g{g}"


def messages(g):
    routing.arms(g)
    return home()/f"messages_g{g}.json"


def clear(g):
    routing.arms(g)
    for j in range(g, 6):
        for path in (root(j), messages(j), *files(j)):
            require(not path.exists() and not path.is_symlink(), "already prepared or reserved")
    require(not (AREA/"prediction.lock").exists())


def opening(config):
    file = AREA/"writer.md"
    key = config["inputs"]["files"][file.relative_to(REPO).as_posix()]
    return e.read(file, key).decode("ascii")


def save(path, data, create):
    value = encoded(data)
    if create:
        return e.put(path, value)
    require(e.read(path) == value, "different projection")
    return sha(value)


if __name__ == "__main__":
    sys.addaudithook(e.offline)
    require(len(sys.argv) == 4 and sys.argv[1] in ("--record", "--check"))
    if sys.argv[1] == "--record":
        clear(1)
    print("design", save(LOCK, protocol(*sys.argv[2:]), sys.argv[1] == "--record"))
