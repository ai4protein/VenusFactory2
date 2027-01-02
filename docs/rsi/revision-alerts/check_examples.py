"""Check the revision-alert procedures on invented records in a temporary copy."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
INPUTS = """
ADMISSION.md EVALUATION.md HYPOTHESES.md PRIOR.md SAMPLING.md STATISTICS.md WRITING.md
alert_aggregate.py alert_budget.py alert_contrasts.py alert_evaluate.py alert_inputs.py
alert_intervals.py alert_ledger.py alert_paths.py alert_protocol.py alert_readback.py
alert_recompute.py alert_summary.py alias_bridge.py balance.py baselines.py calendar_roles.py
collection_audit.py crosschecks.py identity.py intake_readback.py issue.py matched_values.py
prompt_rules.py receipts.py rehearsal_followup.json rehearse_alerts.py routing.py schema.py screen.py
simulation_followup.json source.py split_check.py study_runtime.py test_alert_aggregate.py
test_alert_budget.py test_alert_evaluate.py test_alert_paths.py test_alert_readback.py
test_alert_statistics.py test_alert_summary.py test_alias_bridge.py test_baselines.py
test_collection_audit.py test_delivery.py test_identity.py test_intake_flow.py test_intake_readback.py test_packs.py
test_routing.py test_source.py trial_packs.py usage.py writer.md
POSSIBLE.md possible.py test_possible.py first_frame.py first_frame.json first_collection.json
""".split()
EXTRA = ("src/agent/scientist/evidence_lab/forecast_feedback.py", "tests/rsi/test_review_forecast_feedback.py")


def earlier():
    path = HERE.parent / "assessment-changes" / "check_examples.py"
    spec = spec_from_file_location("assessment_examples", path)
    previous = module_from_spec(spec)
    spec.loader.exec_module(previous)
    return previous


def stage(destination):
    """Carry over the pinned earlier readers, without any new request or outcome records."""
    if destination.resolve(strict=True) != destination or any(destination.iterdir()):
        raise ValueError("Use an empty temporary directory")
    earlier().stage(destination)
    folder = destination / HERE.relative_to(ROOT)
    if folder.exists() or len(INPUTS) != len(set(INPUTS)):
        raise ValueError("Invalid example tree")
    required = {p.name for p in HERE.glob("test_*.py")}
    if not required.issubset(INPUTS):
        raise ValueError("Include all local tests")
    for name in INPUTS:
        if (Path(name).name != name or not (name.endswith((".py", ".md"))
                or name in {"simulation_followup.json", "rehearsal_followup.json",
                            "first_frame.json", "first_collection.json"})):
            raise ValueError("Use methods, stopped intake counts and invented examples only")
    for path in [*(HERE/name for name in INPUTS), *(ROOT/name for name in EXTRA)]:
        if path.resolve(strict=True) != path or not path.is_file():
            raise ValueError("Unexpected simulation input")
        target = destination / path.relative_to(ROOT)
        target.parent.mkdir(exist_ok=True, parents=True)
        with target.open("xb") as out:
            out.write(path.read_bytes())
    return folder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", type=int, choices=range(1, 7), metavar="WORKERS",
                        help="Also replay predictions for 600 fictitious records using 1 to 6 workers.")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run with assertions enabled.")
    # The cold-start delivery test launches a second interpreter with -S.
    # Make the installed NumPy discoverable there even inside a virtual environment.
    env = earlier().test_environment()
    env.pop("VF2_ALERT_CACHE", None)
    python = [sys.executable, "-B", "-S", "-W", "error", "-X", "utf8"]
    with TemporaryDirectory(prefix="vf2-alert-examples-") as tmp:
        root = Path(tmp).resolve(strict=True)
        folder = stage(root)
        env["PYTHONPATH"] = os.pathsep.join([str(root/"src"), env["PYTHONPATH"]])

        def run(*flags, **options):
            return subprocess.run([*python, *flags], env=env, cwd=folder,
                                  stdin=subprocess.DEVNULL, check=True, **options)

        run("-m", "unittest", "discover", "-q", "-s", str(root/"tests/rsi"))
        run("-m", "unittest", "discover", "-q")
        run("balance.py", "--check")
        if args.replay:
            test = run("rehearse_alerts.py", str(args.replay), stdout=subprocess.PIPE, text=True)
            record = json.loads((folder/"rehearsal_followup.json").read_bytes())
            fields = test.stdout.split()
            if fields[:3] != ["synthetic", record["digest"], str(record["bytes"])]:
                raise ValueError("Different simulated predictions")
            print("Simulated histories, decisions", record["histories"], record["decisions"])


if __name__ == "__main__":
    main()
