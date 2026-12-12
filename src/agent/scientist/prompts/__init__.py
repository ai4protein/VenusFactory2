"""Versioned Scientist instructions shared by the Web research runner and native harnesses."""

import hashlib

VERSION = "scientist.prompts.v3"


def fingerprint(instructions: str) -> dict:
    """Identify the exact rendered text without copying research data to metadata."""
    raw = instructions.encode("utf-8")
    return {"version": VERSION, "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
