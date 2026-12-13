"""Review one local Scientist report history and generate data-only regression suggestions."""

import argparse
import json
import os
import re
import tempfile
from pathlib import Path

from agent.harness.contracts import digest
from backend.web_v2.report_memory import FILE, local_editor, review
from backend.web_v2.research_delivery import report
from utils.scoped_files import read_bytes


def seed(journal, goals):
    """Replay selected closed documents in operator-supplied order, without starting a goal."""
    if journal.name != FILE or journal.parent.is_symlink() or not 1 <= len(goals) <= 1024:
        raise ValueError("Expected a new session report journal and 1 to 1024 task IDs")
    if journal.exists():
        raise FileExistsError("A report journal already exists in this session")
    if len(set(goals)) != len(goals) or any(not re.fullmatch("[a-f0-9]{32}", g) for g in goals):
        raise ValueError("Expected distinct task IDs from one session")
    with tempfile.TemporaryDirectory(dir=journal.parent) as temporary:
        base = Path(temporary)
        for goal in goals:
            saved = json.loads(read_bytes(journal.parent, goal + "/goal.json", max_bytes=8 * 1024**2))
            definition = saved["definition"]
            if (
                saved["definition_sha256"] != digest(definition)
                or definition.get("condition") != "science_goal"
                or saved.get("inflight") is not None
            ):
                raise ValueError("Expected a closed Scientist task with a matching definition")
            editor = local_editor(base / goal, goal, saved["status"], False)
            if editor is None:
                raise ValueError("Task is not closed or document learning is disabled")
            # No workspace, model calls, tools, external references or assessment replay.
            report(saved, editor=editor)
            if editor.outcome != "saved":
                raise ValueError("Could not record a report. No session history was installed")
        review(base / FILE)
        os.link(base / FILE, journal)


def propose(summary, destination):
    destination.mkdir(mode=0o700)
    proposals = set()
    for row in summary["failure_patterns"]:
        for marker in row["errors"]:
            proposals.add((row["field"], marker, row["multiline"]))
    for field, marker, multiline in sorted(proposals):
        # These names come exclusively from the decoder's closed vocabulary.
        name = f"{field}-{marker}-{'multi' if multiline else 'single'}.json"
        data = {"field": field, "marker": marker, "multiline": multiline}
        with (destination / name).open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(data, sort_keys=True) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("journal", type=Path)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument(
        "--seed-from", nargs="+", metavar="GOAL", help="New journal only. Closed IDs in chronological order"
    )
    actions.add_argument("--propose", type=Path, help="New directory outside the repository")
    actions.add_argument("--restore", type=int, help="Append an explicit return to a previously accepted version")
    args = parser.parse_args()
    if args.seed_from:
        seed(args.journal, args.seed_from)
    summary = review(args.journal, args.restore)
    if args.propose is not None:
        propose(summary, args.propose)
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
