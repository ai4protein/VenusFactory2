"""Check the complete revision workflow on invented records with no service requests."""
import argparse
from contextlib import redirect_stdout
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_examples
from prepare import HERE, STUDY, need


MARK = "Fictitious inputs only. No model calls.\n"
INDICATOR = "INVENTED-INPUTS-ONLY.txt"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def check_workspace(area, cache):
    """The child has one new working copy and one disposable cache."""
    parent = area.parents[2].parent
    need(area == parent/"methods"/STUDY and area.resolve() == area, "Wrong working folder")
    need(cache == parent/"fictional" and cache.resolve() == cache, "Wrong cache")
    need((parent/INDICATOR).read_text(encoding="ascii") == MARK, "Missing simulation marker")
    need(not any(k.upper().startswith(("CODEX_", "OPENAI_", "ANTHROPIC_")) for k in os.environ),
         "Unexpected client environment")


def write_fixtures(area, cache):
    """Exercise the same separation, reservation and fallback code as the study."""
    import alert_protocol as plan
    import alert_budget
    import balance
    import baselines
    import intake_readback
    import trial_packs
    import usage
    from source import read, encoded
    from study_runtime import editions as e
    from test_intake_flow import collect

    need(plan.home() == cache and not any(cache.iterdir()), "Nonempty cache")
    catalog, selection, split = collect(cache)
    for name in ("collection.json", "eligibility.json", "partitions.json"):
        e.put(area/name, encoded(read(cache/name)))
    info, links, roles = intake_readback.audit(digest(area/"collection.json"), digest(area/"eligibility.json"))
    need(roles == selection["allocation"] and split == digest(area/"partitions.json"), "Different allocation")
    need(info["attempts"] == info["pages"]+1 and catalog["timing"]["statuses"]["network"] == 1,
         "Simulated retry missing")
    need(links["excluded_for_repeat"] == links["linked"] == 1, "Unexpected exclusions")
    need([s["targets"] for s in roles["evaluation"].values()] == [300, 300], "Target count")
    admission, _ = baselines.develop(cache, split)
    need(admission["admitted"] and not admission["failures"], "Ineligible test data")
    entry = e.put(area/"admission.json", encoded(admission))
    design = plan.protocol(digest(plan.PRACTICE), entry)
    pin = e.put(area/"design.lock", encoded(design))
    need(plan.locked(pin)["slots"] == 153, "Writing slots")
    previous = None
    for g in range(1, 6):
        packet, cost, delivered, checked = plan.files(g)
        trial_packs.run(["--record", str(g), pin, previous or "start"])
        earlier, _ = usage.earlier(g, pin, previous, design)
        manifest = e.document(packet)
        messages = e.document(plan.messages(g), manifest["messages"])
        _, record, proof, _, _ = balance.simulate(g, manifest, messages, plan.opening(design), earlier)
        need(record["charges"]["all"]["response_status"]["invalid_expression"] == 1, "Missing failed draft")
        need(e.put(cost, encoded(record)) == proof["records"], "Invalid cost record")
        stamp = e.put(delivered, encoded(proof))
        for mode in ("--record", "--check"):
            usage.run([mode, str(g), stamp])
        previous = digest(checked)
    need(len(usage.earlier(6, pin, previous, design)[0]) == 153, "Incomplete writing history")
    stamp = alert_budget.record(pin, previous, True)
    need(alert_budget.record(pin, previous, False) == stamp, "Changed usage")


def read_fixtures(area, cache):
    """Repeat the aggregate checks with all per-paper data inaccessible to the reader."""
    def reject(event, args):
        if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
            if Path(os.fsdecode(args[0])).absolute().is_relative_to(cache):
                raise PermissionError("The reader attempted to open the simulation cache")

    sys.addaudithook(reject)
    import alert_readback
    import pace
    import possible
    import read_pace

    sys.path.insert(0, str(area/"observations"))
    import read_curves

    stats = digest(area/"statistics.lock")
    usage, counts, evidence = alert_readback.audit(stats, digest(area/"writing.lock"))
    need(usage["n"] == 153 and usage["status"]["invalid_expression"] == 5, "Incomplete accounting")
    need(sum(v["n"] for v in counts.values()) == 600, "Different targets")
    need(evidence["checked_endpoints"] == 468, "Incomplete comparison")
    limits = possible.verify(digest(area/"possible.lock"), digest(area/"outcomes.lock"))
    need(sum(map(len, limits.values())) == 100, "Incomplete ranges")
    _, checks = read_curves.audit(digest(area/"observations/curves.lock"), stats)
    need(checks["paired"] == 150 and checks["primary_pairs"] == 30, "Inconsistent observation counts")
    for name, value in zip(pace.OUTPUT, pace.analyze(area, stats), strict=True):
        with (area/name).open("xb") as f:
            need(f.write(value) == len(value), "Short comparison file")
    result = read_pace.verify(area, stats, digest(area/"pace.lock"), HERE)
    need(result["estimates"] == 168 and result["simultaneous"] == 24, "Incomplete early or late changes")


def child(stage):
    area = Path.cwd()
    cache = Path(os.environ["VF2_TRANSFER_CACHE"])
    check_workspace(area, cache)
    sys.path.insert(0, str(area))
    from study_runtime import editions as e
    from source import AREA

    need(AREA == area and e.ROOT == area.parents[2], "Wrong study")
    sys.addaudithook(e.offline)
    with redirect_stdout(io.StringIO()):
        {"write": write_fixtures, "read": read_fixtures}[stage](area, cache)


def run(parent, workers):
    root, cache = parent/"methods", parent/"fictional"
    root.mkdir()
    cache.mkdir()
    (parent/INDICATOR).write_text(MARK, encoding="ascii")
    area = check_examples.stage(root)
    env = check_examples.test_environment(root)
    env["VF2_TRANSFER_CACHE"] = str(cache)
    python = [sys.executable, "-B", "-S", "-W", "error", "-X", "utf8", "-u"]

    def launch(*args):
        print("Synthetic check", args[-1] if args[0] == "-c" else args[0], flush=True)
        subprocess.run([*python, *args], check=True, stdin=subprocess.DEVNULL, cwd=area, env=env)

    def fixture(name):
        launch("-c", "import sys; sys.path.insert(0, sys.argv[1]); import check_pipeline; "
               "check_pipeline.child(sys.argv[2])", str(HERE), name)

    def pin(file):
        return digest(area/file)

    fixture("write")
    launch("alert_evaluate.py", "bind", "--record", workers, pin("design.lock"), pin("verified_g5.lock"))
    launch("alert_evaluate.py", "project", "--record", workers, pin("evaluation.lock"))
    launch("alert_evaluate.py", "replay", "--record", workers, pin("prediction.lock"))
    replay = pin("replay.lock")
    launch("possible.py", "--record", replay)
    launch("observations/prefix_forecasts.py", "--record", workers, replay)
    checked = json.loads((area/"replay.lock").read_bytes())
    need(checked["matched"] is True and checked["prediction"] == pin("prediction.lock"), "Replay failed")
    for file in ("possible.lock", "observations/prefix.lock"):
        need(json.loads((area/file).read_bytes())["replay"] == replay, "Mismatch before grading")
    need(not (area/"outcomes.lock").exists(), "Premature grading")
    launch("alert_evaluate.py", "score", "--record", workers, replay)
    outcome = pin("outcomes.lock")
    launch("observations/prefix_totals.py", "--record", workers, pin("observations/prefix.lock"), outcome)
    for mode in ("--record", "--check"):
        launch("alert_summary.py", mode, outcome)
        launch("observations/budget_curves.py", mode, pin("observations/counts.lock"), pin("statistics.lock"))
    fixture("read")
    print("Synthetic only. 600 targets, 153 slots, five deliberate invalid drafts, zero model calls.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", choices=tuple("123456"), default="2")
    args = parser.parse_args()
    need(__debug__, "Use Python with assertions enabled")
    with TemporaryDirectory(prefix="transfer-fictional-") as tmp:
        run(Path(tmp).resolve(), args.workers)


if __name__ == "__main__":
    main()
