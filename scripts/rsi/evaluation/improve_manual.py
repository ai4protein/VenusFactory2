"""Improve local help ranking from reviewed questions, never from private chats."""

import argparse
import hashlib
import json
import os
import re
import tempfile
import unicodedata
from contextlib import contextmanager
from pathlib import Path

from scripts.rsi.evaluation.framework_history import digest, read

from mcp_tools.tools import manual_ranking as rank
from mcp_tools.tools import platform_manual as manual

PROTOCOL = "manual-corrections.v1"
COLLECTIONS = ("feedback", "validation", "holdout")
MAX_ROWS = 512


def check(ok, message):
    if not ok:
        raise ValueError(message)


def inputs():
    from mcp_tools.tools.runtime_tool_policy import assert_tool_allowed, is_online_mode

    assert_tool_allowed("query_platform_manual")
    check(not is_online_mode(), "local help only")
    catalog = json.loads(manual._read("catalog.json"))
    anchors = {}
    corpus = {}
    for lang in rank.LANGUAGES:
        documents = {}
        for item in catalog["sections"]:
            content = manual._read(item["files"][lang])
            documents[item["key"]] = hashlib.sha256(content.encode()).hexdigest()
            if item["key"] in rank.TOPICS:
                anchors[lang, item["key"]] = {a for a, _, body in manual._chunks(content) if body}
        corpus[lang] = rank.corpus(catalog, documents)
    return catalog, corpus, anchors


def material(row):
    normalized = unicodedata.normalize("NFKC", row["query"]).casefold()
    return digest(re.sub(r"[\W_]+", "", normalized))


def validate_panels(panels, anchors, used):
    seen = set(used)
    ids = set()
    check(set(panels) == set(COLLECTIONS), "three panels required")
    for group in COLLECTIONS:
        rows = panels[group]
        check(isinstance(rows, list) and 1 <= len(rows) <= MAX_ROWS, "invalid panel size")
        for r in rows:
            check(isinstance(r, dict) and set(r) == {"query", "language", "section", "anchors", "id"}, "invalid case")
            key = r["id"]
            check(
                isinstance(key, str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", key) and key not in ids,
                "duplicate or invalid ID",
            )
            ids.add(key)
            lang = r["language"]
            check(
                lang in rank.LANGUAGES and isinstance(r["section"], str) and r["section"] in rank.TOPICS,
                "outside help topics",
            )
            targets = r["anchors"]
            check(
                isinstance(targets, list)
                and 0 < len(targets) <= 4
                and all(isinstance(x, str) for x in targets)
                and len(set(targets)) == len(targets)
                and set(targets) <= anchors[lang, r["section"]],
                "invalid heading",
            )
            check(
                isinstance(r["query"], str)
                and len(r["query"]) <= manual.MAX_QUERY_LENGTH
                and manual._tokens(r["query"]),
                "empty or oversized question",
            )
            h = material(r)
            check(h not in seen, "repeated assessment or feedback material")
            seen.add(h)
        check(
            {(r["language"], r["section"]) for r in rows}
            == {(lang, k) for lang in rank.LANGUAGES for k in rank.TOPICS},
            "unbalanced help coverage",
        )


def profile(weights, corpus):
    check(rank.valid(weights), "invalid candidate weights")
    value = {"schema": rank.FORMAT, "corpus": corpus, "weights": weights}
    return dict(value, sha256=digest(value))


def compile_cases(rows, catalog, corpus):
    cases = []
    for r in rows:
        lang = r["language"]
        words = manual._tokens(r["query"])
        found, terms, docs = manual._matches(catalog["sections"], lang, words, r["query"], "")
        check(rank.corpus(catalog, docs) == corpus[lang], "manual changed while indexing")
        vectors = rank.vectorize(found, words, terms, manual._tokens)
        cases.append((r, vectors, [x[1]["url"] for x in found]))
    return cases


def position(r, urls):
    target = {f"/{r['language']}/manual/{r['section']}#{a}" for a in r["anchors"]}
    return next((i + 1 for i, u in enumerate(urls[:3]) if u in target), 0)


def predict(cases, weights):
    values = {}
    for r, vectors, urls in cases:
        front = urls[:3]
        for slot, i in zip(vectors, rank.order(vectors, weights[r["language"]]), strict=True):
            if slot >= 3:
                break
            front[slot] = urls[i]
        values[r["id"]] = position(r, front)
    return values


def metrics(scores):
    ranks = list(scores.values())
    return {
        "n": len(ranks),
        "first": ranks.count(1),
        "top3": sum(x > 0 for x in ranks),
        "rr6": sum((0, 6, 3, 2)[x] for x in ranks),
    }


def by_language(scores, rows):
    return {lang: metrics({r["id"]: scores[r["id"]] for r in rows if r["language"] == lang}) for lang in rank.LANGUAGES}


def gate(prior, candidate, rows):
    a, b = metrics(prior), metrics(candidate)
    reasons = []
    for key in ("first", "top3", "rr6"):
        if b[key] < a[key]:
            reasons.append(key + "_regression")
    if b["first"] <= a["first"] and b["rr6"] <= a["rr6"]:
        reasons.append("no_strict_gain")
    old, new = by_language(prior, rows), by_language(candidate, rows)
    for lang in rank.LANGUAGES:
        if new[lang]["first"] < old[lang]["first"]:
            reasons.append(lang + "_first_regression")
    return {
        "prior": a,
        "candidate": b,
        "prior_language": old,
        "candidate_language": new,
        "improved": [i for i, x in prior.items() if x != 1 and candidate[i] == 1],
        "lost": [i for i, x in prior.items() if x == 1 and candidate[i] != 1],
        "reasons": reasons,
        "accepted": not reasons,
    }


def quality(scores):
    m = metrics(scores)
    return 6 * m["first"] + m["rr6"] + 2 * m["top3"], m["first"], m["top3"]


def propose(cases, weights, attempted):
    """Choose a single coordinate from observed errors, without validation labels."""
    candidates = []
    for lang in rank.LANGUAGES:
        items = [x for x in cases if x[0]["language"] == lang]
        scores = predict(items, weights)
        base = quality(scores)
        failures = {k for k, v in scores.items() if v != 1}
        if not failures:
            continue
        for i, old in enumerate(weights[lang]):
            for val in sorted({0, 1, 2, 4, 8, 16, old // 2, min(16, old + 1)} - {old}):
                vector = weights[lang].copy()
                vector[i] = val
                proposal = {**weights, lang: vector}
                if not any(vector) or digest(proposal) in attempted:
                    continue
                new = predict(items, proposal)
                delta = tuple(b - a for a, b in zip(base, quality(new), strict=True))
                if delta > (0, 0, 0):
                    fixed = sorted(k for k in failures if new[k] == 1)
                    candidates.append(
                        (
                            (*delta, -abs(val - old)),
                            proposal,
                            {
                                "language": lang,
                                "feature": rank.FEATURES[i],
                                "old": old,
                                "new": val,
                                "corrected": fixed,
                                "feedback_before": metrics(scores),
                                "feedback_after": metrics(new),
                            },
                        )
                    )
    return max(candidates, key=lambda item: item[0])[1:] if candidates else None


def develop(feedback, validation, weights, rounds):
    seen = {digest(weights)}
    trace = []
    current = predict(validation, weights)
    for _ in range(rounds):
        proposal = propose(feedback, weights, seen)
        if not proposal:
            break
        candidate, change = proposal
        stamp = digest(candidate)
        seen.add(stamp)
        scored = predict(validation, candidate)
        decision = gate(current, scored, [r for r, _, _ in validation])
        trace.append(
            {
                "parent": digest(weights),
                "candidate": stamp,
                "weights": candidate,
                "change": change,
                "validation": decision,
            }
        )
        if decision["accepted"]:
            weights, current = candidate, scored
    return weights, trace


def atomic(path, payload, replace=False):
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".staged-")
    try:
        with os.fdopen(fd, "w", encoding="utf8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        if replace:
            os.replace(temp, path)
        else:
            os.link(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


class StateBusy(BlockingIOError):
    """Another local command holds the manual state lock."""


@contextmanager
def lock(folder):
    import fcntl

    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (folder / ".writer.lock").open("a") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise StateBusy("manual state is busy") from exc
        yield


def history(folder, corpus):
    events = []
    for path in sorted(folder.glob("event-*.json")):
        row = read(path)
        seal = row.pop("sha256")
        check(
            path.name == f"event-{len(events):08d}.json"
            and row["previous"] == (events[-1]["sha256"] if events else None)
            and digest(row) == seal,
            "damaged history chain",
        )
        check(row["corpus"] == corpus and row["protocol"] == PROTOCOL, "manual or protocol changed, use a fresh state")
        events.append(dict(row, sha256=seal))
    return events


def append(folder, events, corpus, action, **payload):
    row = dict(
        previous=events[-1]["sha256"] if events else None, protocol=PROTOCOL, corpus=corpus, action=action, **payload
    )
    row["sha256"] = digest(row)
    atomic(folder / f"event-{len(events):08d}.json", row)
    events.append(row)
    return row


def active(events):
    return next((e["active"] for e in reversed(events) if "active" in e), rank.baseline())


def projection_matches(path, expected):
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 4096:
            return False
        return digest(read(path)) == digest(expected)
    except (OSError, ValueError, RecursionError):
        return False


def publish(folder, events, corpus):
    current = profile(active(events), corpus)
    path = folder / "active.json"
    if not projection_matches(path, current):
        atomic(path, current, replace=True)
    return current["sha256"]


def playback(rows, weights, corpus, folder):
    """Run the actual local help entry point in this dedicated CLI process."""
    previous = os.environ.get(rank.ENV)
    outputs = []
    scores = {}
    try:
        with tempfile.TemporaryDirectory(dir=folder) as stage:
            path = Path(stage) / "profile.json"
            artifact = profile(weights, corpus)
            atomic(path, artifact)
            os.environ[rank.ENV] = str(path.resolve())
            for r in rows:
                result = manual.query_manual(query=r["query"], language=r["language"], limit=3)
                check(result.get("ranking_revision") == artifact["sha256"], "profile was not applied")
                items = result["results"]
                check(
                    all(item["citation_markdown"].endswith("](" + item["url"] + ")") for item in items)
                    and sum(len(x["content"]) for x in items) <= 14000,
                    "citation or budget regression",
                )
                urls = [item["url"] for item in items]
                scores[r["id"]] = position(r, urls)
                outputs.append({"id": r["id"], "urls": urls})
    finally:
        if previous is None:
            os.environ.pop(rank.ENV, None)
        else:
            os.environ[rank.ENV] = previous
    return scores, outputs


def learn(folder, panels, rounds):
    check(type(rounds) is int and 1 <= rounds <= 16, "rounds out of range")
    with lock(folder):
        catalog, corpus, anchors = inputs()
        events = history(folder, corpus)
        used = {key for e in events for key in e.get("materials", [])}
        validate_panels(panels, anchors, used)
        starting = active(events)
        registration = append(
            folder,
            events,
            corpus,
            "reserve",
            start=digest(starting),
            rounds=rounds,
            panels={name: digest(rows) for name, rows in panels.items()},
            materials=sorted(material(row) for rows in panels.values() for row in rows),
        )
        ticket = registration["sha256"]
        try:
            development = compile_cases(panels["feedback"], catalog, corpus)
            validation = compile_cases(panels["validation"], catalog, corpus)
            frozen, trace = develop(development, validation, starting, rounds)
            freeze = append(folder, events, corpus, "freeze", ticket=ticket, trace=trace, candidate=frozen)
            rows = panels["holdout"]
            prior, original = playback(rows, starting, corpus, folder)
            proposed, output = playback(rows, frozen, corpus, folder)
            decision = gate(prior, proposed, rows)
            check(inputs()[1] == corpus, "manual changed during review")
            selected = frozen if decision["accepted"] else starting
            result = append(
                folder,
                events,
                corpus,
                "review",
                ticket=ticket,
                freeze=freeze["sha256"],
                holdout=decision,
                active=selected,
                predictions={"baseline": original, "candidate": output},
            )
        except Exception as exc:
            append(folder, events, corpus, "interrupted", ticket=ticket, error=type(exc).__name__)
            raise
        seal = publish(folder, events, corpus)
        return {
            "ticket": ticket,
            "decision": result["sha256"],
            "active": seal,
            "steps": len(trace),
            "holdout": decision,
        }


def manage(folder, action, target=None):
    with lock(folder):
        _, corpus, _ = inputs()
        events = history(folder, corpus)
        options = [rank.baseline()] + [
            e["active"] for e in events if e["action"] == "review" and e["holdout"]["accepted"]
        ]
        approved = {profile(w, corpus)["sha256"]: w for w in options}
        if action == "rollback":
            check(target in approved, "unknown or unapproved version")
            append(folder, events, corpus, "rollback", active=approved[target], target=target)
        if action in {"rollback", "sync"}:
            publish(folder, events, corpus)
        expected = profile(active(events), corpus)
        path = folder / "active.json"
        return {
            "events": len(events),
            "head": events[-1]["sha256"] if events else None,
            "approved": list(approved),
            "active": expected["sha256"],
            "in_sync": projection_matches(path, expected),
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True)
    actions = parser.add_subparsers(dest="action", required=True)
    learning = actions.add_parser("learn")
    learning.add_argument("--rounds", type=int, default=8)
    for group in COLLECTIONS:
        learning.add_argument("--" + group, type=Path, required=True)
    actions.add_parser("status")
    actions.add_parser("sync")
    actions.add_parser("rollback").add_argument("target")
    args = parser.parse_args()
    folder = args.state.resolve()
    try:
        if args.action == "learn":
            panels = {k: read(getattr(args, k)) for k in COLLECTIONS}
            result = learn(folder, panels, args.rounds)
        else:
            result = manage(folder, args.action, getattr(args, "target", None))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
