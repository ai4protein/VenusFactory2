"""Generate a literature-screening rollback proposal. This command never applies a rule."""

import argparse
import json
import re
import time
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

from . import desktop, router
from .accounting import report, save, usage
from .expression import check
from .prompts import BUILD, FEEDBACK, IDEA, INTRO

STAGES = {"idea": ("name", "proposal", "failure"), "implementation": ("expr",)}


def _unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Duplicate fields")
    return data


def _parse(raw, fields):
    if not isinstance(raw, str) or len(raw) > 6000:
        raise ValueError("Missing or oversized answer")
    data = json.loads(raw, object_pairs_hook=_unique)
    if not isinstance(data, dict) or data.keys() != set(fields):
        raise ValueError("Wrong response schema")
    for value in data.values():
        if not isinstance(value, str) or not value.strip() or len(value) > 1800:
            raise ValueError("Expected a short string")
        value.encode("utf-8")
    if "expr" in data:
        check(data["expr"])
    return data


def _attempt(args, route, stage, prompt, rows):
    folder = args.output / route / stage
    folder.mkdir(parents=True)
    fields = STAGES[stage]
    row = {
        "route": route,
        "stage": stage,
        "requested": router.MODEL if route == "router" else "desktop-default",
        "status": "interrupted",
        "started_utc": datetime.now(UTC).isoformat(),
        "prompt_sha256": sha256(prompt.encode()).hexdigest(),
        **usage(None),
    }
    save(folder / "started.json", row)
    with (folder / "prompt.txt").open("xb") as stream:
        stream.write(prompt.encode())
    start = time.monotonic()
    try:
        try:
            if route == "router":
                raw = router.request(row, prompt, args)
            else:
                raw = desktop.request(row, prompt, fields)
            if row.get("error"):
                row["status"] = "failed"
                return None
            if isinstance(raw, str):
                row["answer_sha256"] = sha256(raw.encode()).hexdigest()
            parsed = _parse(raw, fields)
        except Exception as exc:
            # HTTP bodies, subprocess logs and exception messages can contain credentials.
            row.update(error=type(exc).__name__, status="failed")
            return None
        save(folder / "parsed.json", parsed)
        row["status"] = "ok"
        return parsed
    finally:
        row.update(seconds=round(time.monotonic() - start, 3), finished_utc=datetime.now(UTC).isoformat())
        save(folder / "receipt.json", row)
        rows.append(row)


def propose(args):
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    rows = []
    selected = None
    try:
        for route in ("router", "codex") if args.desktop else ("router",):
            # Start both stages afresh after a failed route. Never relay another provider's text.
            idea = _attempt(args, route, "idea", INTRO + FEEDBACK + IDEA, rows)
            if idea is not None:
                prompt = INTRO + BUILD + json.dumps(idea, sort_keys=True, ensure_ascii=False)
                if _attempt(args, route, "implementation", prompt, rows) is not None:
                    selected = route
                    break
            if rows[-1]["cost_usd"] not in (0, None):
                break
    finally:
        status = report(args.output, rows, selected)
    return status


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="A new directory for receipts and candidates")
    parser.add_argument(
        "--desktop", action="store_true", help="Permit signed-in Codex fallback after a failed free route"
    )
    parser.add_argument("--env-file", help="Read OPENROUTER_API_KEY on the free provider host from this dotenv file")
    parser.add_argument("--free-ssh", help="Optional SSH alias for the free provider host")
    parser.add_argument("--remote-root", help="Repository directory on the free provider host")
    parser.add_argument("--remote-python", default="python3", help="Python executable on the free provider host")
    args = parser.parse_args(argv)
    if args.free_ssh is not None and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", args.free_ssh):
        parser.error("Expected an SSH host alias")
    if bool(args.free_ssh) != bool(args.remote_root):
        parser.error("--free-ssh and --remote-root must be supplied together")
    if args.output.exists():
        parser.error("Use a new output directory")
    status = propose(args)
    print(json.dumps(status, sort_keys=True))
    return 0 if status["proposal_from"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
