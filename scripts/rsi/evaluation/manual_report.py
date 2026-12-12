"""Describe old help assessments against the current local ranking without changing it."""

import argparse
import json
import tempfile
from pathlib import Path

from scripts.rsi.evaluation import improve_manual as learning
from scripts.rsi.evaluation.framework_history import digest, read
from scripts.rsi.evaluation.manual_queue import READY, manifest, panels

from mcp_tools.tools import manual_ranking as rank


def compare(rows, prior, active):
    def counts(group):
        keys = [r["id"] for r in group]
        before = learning.metrics({i: prior[i] for i in keys})
        after = learning.metrics({i: active[i] for i in keys})
        return {
            "baseline": before,
            "active": after,
            "gained_first": sum(prior[i] != 1 and active[i] == 1 for i in keys),
            "lost_first": sum(prior[i] == 1 and active[i] != 1 for i in keys),
            "declines": [k for k in ("first", "top3", "rr6") if after[k] < before[k]],
        }

    report = {"overall": counts(rows)}
    for field in ("language", "section"):
        report["by_" + field] = {
            v: counts([r for r in rows if r[field] == v]) for v in sorted({r[field] for r in rows})
        }
    return report


def report(inbox, state):
    """Use only sealed, reviewed batches. Never consult pending or interrupted questions."""
    learning.check(inbox.is_dir() and not inbox.is_symlink() and state.is_dir(), "invalid inbox or state")
    _, corpus, anchors = learning.inputs()
    with learning.lock(state):
        events = learning.history(state, corpus)
        current = learning.active(events)
        profile = learning.profile(current, corpus)
        learning.check(learning.projection_matches(state / "active.json", profile), "run sync before reporting")
        reviews = {e["ticket"]: e for e in events if e["action"] == "review"}
        registered = {
            digest(e["panels"]): reviews[e["sha256"]]
            for e in events
            if e["action"] == "reserve" and e["sha256"] in reviews
        }
        batches = {}
        all_rows = []
        seen = set()
        for batch in sorted(inbox.iterdir()):
            receipt = batch / READY
            if not batch.is_dir() or batch.is_symlink() or not receipt.exists():
                continue
            learning.check(
                receipt.is_file() and not receipt.is_symlink() and receipt.stat().st_size <= 4096, "invalid receipt"
            )
            sealed = read(receipt)
            learning.check(isinstance(sealed, dict) and isinstance(sealed.get("panels"), dict), "invalid receipt")
            key = digest(sealed["panels"])
            if key not in registered:
                continue
            decision = registered.pop(key)
            data = panels(batch)
            learning.check(sealed == manifest(data, corpus), "sealed batch or manual changed")
            learning.validate_panels(data, anchors, seen)
            seen.update(learning.material(row) for rows in data.values() for row in rows)
            rows = data["holdout"]
            scores = {}
            for name in ("baseline", "candidate"):
                outputs = decision["predictions"][name]
                learning.check([x["id"] for x in outputs] == [r["id"] for r in rows], "incomplete recorded answers")
                scores[name] = {r["id"]: learning.position(r, x["urls"]) for r, x in zip(rows, outputs, strict=True)}
            checked = learning.gate(scores["baseline"], scores["candidate"], rows)
            learning.check(checked == decision["holdout"], "recorded review mismatch")
            # Prefix by ticket so IDs reused between distinct batches cannot overwrite one another.
            tagged = [dict(r, id=decision["ticket"] + "/" + r["id"]) for r in rows]
            all_rows.extend(tagged)
            batches[batch.name] = (tagged, checked["accepted"])
        learning.check(not registered and len(batches) == len(reviews) and all_rows, "reviewed batch missing")
        with tempfile.TemporaryDirectory() as workspace:
            before, _ = learning.playback(all_rows, rank.baseline(), corpus, Path(workspace))
            after, _ = learning.playback(all_rows, current, corpus, Path(workspace))
        learning.check(learning.inputs()[1] == corpus, "manual changed during audit")
        return {
            "retrospective": True,
            "active": profile["sha256"],
            "head": events[-1]["sha256"],
            "combined": compare(all_rows, before, after),
            "panels": {
                key: dict(compare(rows, before, after), original_review_accepted=accepted)
                for key, (rows, accepted) in batches.items()
            },
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inbox", type=Path)
    parser.add_argument("--state", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = report(args.inbox, args.state.resolve())
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
