"""Verify a staged Harness with its real binary, then optionally one free OpenRouter route."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
from scripts.bootstrap import harnesses
from scripts.bootstrap.common import atomic_json

SCHEMA = "venus.harness-acceptance.v1"
SUITES = {
    "deepseek-harness": "test_native_dsh_recovery.py",
    "codex": "test_native_codex_compaction.py",
    "claude-code": "test_native_claude_candidate.py",
    "kimi-code": "test_native_kimi_web.py",
}


def test_nodes(name, version):
    suite = "tests/harness/providers/" + SUITES[name]
    if name != "kimi-code":
        return [suite]
    base = suite + "::test_actual_kimi_system_binding_tool_use_and_cleanup"
    if version == "0.19.2":
        return [base + "[legacy-tool]"]
    return [base + "[web-tool]", base + "[web-reconnect]",
            suite + "::test_actual_native_cancellation_reaps_children_and_removes_credentials"]


def offline_result(xml, returncode):
    try:
        cases = ET.parse(xml).findall(".//testcase")
    except (OSError, ET.ParseError):
        return {"status": "failed", "reason": "No complete native test report", "exit_code": returncode}
    skipped = [c.get("name") for c in cases if c.find("skipped") is not None]
    failed = [c.get("name") for c in cases if any(c.find(tag) is not None for tag in ("error", "failure"))]
    return {"status": "passed" if returncode == 0 and cases and not skipped and not failed else "failed",
            "tests": len(cases), "skipped": skipped, "failed": failed, "exit_code": returncode}


def offline_sandbox(name, paths, output):
    from agent.harness.python_runtime_mounts import python_runtime_mounts
    from agent.harness.system_mounts import system_mounts

    # Build a new root. A staged installation is often below the production
    # repository or an operator's home; neither parent belongs in the test.
    command = ["bwrap", "--die-with-parent", "--new-session", "--unshare-user",
               "--unshare-net", "--unshare-pid", "--unshare-ipc", "--unshare-uts",
               "--cap-drop", "ALL", *system_mounts(), *python_runtime_mounts(sys.prefix),
               "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp",
               "--dir", "/tmp/private-home"]
    project = Path("/project")
    sources = (
        "src/agent/harness", "src/agent/rsi/engine", "src/agent/kimi_client.py",
        "src/agent/rsi/layout.py", "src/agent/rsi/_compat.py",
        "backend/compute/access.py", "backend/scheduler", "backend/web_v2/job_queue.py", "backend/web_v2/task_store.py",
        "backend/web_v2/runtime_paths.py", "backend/web_v2/usage_store.py", "mcp_tools/scheduler/receipt_binding.py",
        "src/utils/scoped_files.py", "src/config.py", "src/logger.py", "scripts/rsi/run_harness_probe.py",
        "configs/harness/versions.json", "model-config.yaml.example", "tests/conftest.py",
        "tests/harness/providers/" + SUITES[name],
    )
    for relative in sources:
        command.extend(["--ro-bind", str(ROOT / relative), str(project / relative)])
    # The CLI is self-contained and the optional SDK has its own import tree.
    # Preserve the SDK executable's relative path for its native worker.
    mapped = {}
    site = paths.get("dsh_site")
    for key, value in paths.items():
        source = Path(value).resolve(strict=True)
        if key == "dsh_bin" and site and source.is_relative_to(Path(site).resolve()):
            mapped[key] = str(Path("/candidate/site") / source.relative_to(Path(site).resolve()))
            continue
        if key == "codex_bin":
            command.extend(["--ro-bind", str(source.parent.parent), "/candidate/codex"])
            mapped[key] = "/candidate/codex/bin/" + source.name
            continue
        destination = "/candidate/site" if key == "dsh_site" else "/candidate/" + source.name
        command.extend(["--ro-bind", str(source), destination])
        mapped[key] = destination
    command.extend(["--bind", str(output), "/tmp/results", "--chdir", str(project), "--"])
    return command, mapped


def offline(name, version, paths, output):
    from agent.harness.installation import ENV_KEYS
    command, inside = offline_sandbox(name, paths, output)
    binary = inside[harnesses.RECIPES[name]["key"]]
    env = {
        "PATH": "/opt/venus-runtime/bin:/usr/bin:/bin",
        "LANG": "C.UTF-8", "HOME": "/tmp/private-home", "PYTHONPATH": "/project/src:/project",
        "PYTHONDONTWRITEBYTECODE": "1", "PYTHON_DOTENV_DISABLED": "1",
        "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "WEBUI_V2_MODE": "local",
        "VENUS_USAGE_DB": "/tmp/usage.db", "VENUS_RUNTIME_ROOT": "/tmp/runtime", "VENUS_JOB_QUEUE_ROOT": "/tmp/queue",
        "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
        **{ENV_KEYS[k]: v for k, v in inside.items()},
    }
    if name == "kimi-code":
        env["VENUS_TEST_KIMI_LEGACY_BIN" if version == "0.19.2" else "VENUS_TEST_KIMI_BIN"] = binary
        env["VENUS_TEST_KIMI_VERSION"] = version
    elif name == "claude-code":
        env["VENUS_TEST_CLAUDE_BIN"] = binary
    else:
        env["VENUS_TEST_NATIVE_CODEX" if name == "codex" else "VENUS_TEST_NATIVE_DSH"] = "1"
    # The mock provider and the real CLI share loopback. There is no upstream route.
    command.extend(["/opt/venus-runtime/bin/python",
                    "-m", "pytest", "-q", "-p", "no:cacheprovider", "--tb=short",
                    "--basetemp=/tmp/results/native-work", "--junitxml=/tmp/results/native.xml", *test_nodes(name, version)])
    with (output / "offline.log").open("w") as log:
        result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, env=env, timeout=900)
    return offline_result(output / "native.xml", result.returncode)


async def live(name, model, paths, output, version):
    from dotenv import load_dotenv
    from agent.harness.catalog import free_model
    from agent.harness.failure_summary import public_failure
    from agent.rsi.engine.openrouter_policy import free_model_id, is_openrouter
    from backend.web_v2.agent_execution import catalog, runtime_paths
    from scripts.harness.check_compatibility import probe

    load_dotenv(ROOT / ".env")
    cat = catalog()
    profile, _ = cat.select({"harness": name, "model_id": model})
    binding = profile.model
    if not (is_openrouter(binding.base_url) and free_model_id(binding.model) and free_model(binding)):
        raise ValueError("Select an enabled OpenRouter free model.")
    runtimes = {**runtime_paths(), **{k: str(v) for k, v in paths.items()}}
    if name == "kimi-code":
        runtimes["kimi_candidate_version"] = version
    if not any(row["harness"] == name and row["model_id"] == model and row["ready"]
               for row in cat.public(runtimes)["combinations"]):
        return {"status": "pending", "model_id": model, "reason": "Selected free route is not ready"}
    result = await probe(cat, runtimes, name, model, output / "live")
    if result["passed"]:
        return {"status": "passed", "model_id": model, "tool_executions": result["tool_executions"],
                "stream_chunks": result["stream_chunks"]}
    reason = (result.get("failure") or public_failure(output / "live/requests.jsonl"))["code"]
    return {"status": "pending" if reason == "upstream_rate_limited" else "failed",
            "model_id": model, "reason": reason}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("harness", choices=SUITES)
    parser.add_argument("version")
    parser.add_argument("--root", type=Path, default=ROOT, help="Root containing the staged runtime")
    parser.add_argument("--output", type=Path, required=True, help="A new private evidence directory")
    parser.add_argument("--live-model", help="Explicit configured free OpenRouter model ID")
    args = parser.parse_args(argv)
    root, out = args.root.resolve(), args.output.resolve()
    out.mkdir(parents=True, exist_ok=False, mode=0o700)
    report = {"schema": SCHEMA, "harness": args.harness, "version": args.version, "status": "pending",
              "offline": {"status": "pending"}, "live": {"status": "pending", "reason": "Not run"}}
    revision = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, capture_output=True) if (ROOT / ".git").exists() else None
    if revision is not None and revision.returncode == 0:
        report["revision"] = revision.stdout.strip()
    report["started_at"] = datetime.now(timezone.utc).isoformat()
    section = "offline"
    try:
        record = harnesses.candidate_receipt(root, args.harness, args.version)
        report.update(binary_sha256=record["binary_sha256"], paths=record["paths"])
        if "sdk_sha256" in record:
            report["sdk_sha256"] = record["sdk_sha256"]
        paths = {k: root / v for k, v in record["paths"].items()}
        report["offline"] = offline(args.harness, args.version, paths, out)
        atomic_json(out / "report.json", report)
        if report["offline"]["status"] == "passed" and args.live_model:
            section = "live"
            report["live"] = asyncio.run(live(args.harness, args.live_model, paths, out, args.version))
        checked = harnesses.candidate_receipt(root, args.harness, args.version)
        if any(checked.get(k) != record.get(k) for k in ("paths", "binary_sha256", "sdk_sha256")):
            raise ValueError("Staged runtime changed during acceptance.")
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
        report[section] = {"status": "failed", "reason": type(exc).__name__}
        if section == "offline":
            print(f"Candidate check failed: {exc}", file=sys.stderr)
    states = {report[phase]["status"] for phase in ("offline", "live")}
    report["status"] = "failed" if "failed" in states else "passed" if states == {"passed"} else "pending"
    atomic_json(out / "report.json", report)
    print(json.dumps(report, indent=2))
    if report["status"] == "failed":
        return 1
    return 3 if args.live_model and report["status"] != "passed" else 0


if __name__ == "__main__":
    os.umask(0o077)
    sys.exit(main())
