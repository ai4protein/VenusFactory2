"""Strictly local UI regressions. The Node program is fixed and JSON arrives only via stdin."""

import hashlib
import json
import subprocess
from pathlib import Path

import pytest


def probe(script: str, *, payload: str = "") -> None:
    result = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=Path(__file__).resolve().parents[2],
        input=payload,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if result.returncode:
        raise AssertionError(result.stderr or result.stdout or f"Node exited with {result.returncode}")


def reviewed(mode):
    directory = Path(__file__).parent / mode / "review_cases"
    for path in sorted(directory.glob("*.json")):
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 128_000:
            raise ValueError("Invalid review fixture")
        source = path.read_text(encoding="utf-8")
        signature = hashlib.sha256(source.encode()).hexdigest()
        if path.name != f"{mode}-{signature[:16]}.json" or json.loads(source)["mode"] != mode:
            raise ValueError("Review fixture changed")
        yield pytest.param(source, id=signature)


def check_case(source):
    probe(
        """
        import { readFileSync } from "node:fs";
        import { verifyCase } from "./frontend/scripts/review-audit.mjs";
        verifyCase(JSON.parse(readFileSync(0, "utf8")));
        """,
        payload=source,
    )
