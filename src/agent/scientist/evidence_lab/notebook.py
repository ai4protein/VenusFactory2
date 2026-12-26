"""Immutable, session-scoped evidence. A failed attempt remains a terminal record."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import re
import time
import uuid
from zipfile import ZIP_DEFLATED, ZipFile

from ..literature_fallback import desktop
from . import engine, prompts

MODEL = "gpt-6.3-astra"
ID = re.compile(r"[0-9a-f]{32}")
ARTIFACTS = ("run.json", "protocol.json", "response.json", "evidence.json", "predictions.json",
             "usage.json", "README.md", "snapshot.json", "sources.csv", "request.txt")
PUBLIC = ("id", "step", "topic", "route", "model", "created_at", "status", "summary",
          "total_tokens", "parent_id", "error", "decision", "generation")


def utc():
    return datetime.now(timezone.utc).isoformat()


def _store(path, value):
    data = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, sort_keys=True,
                                                           indent=2, allow_nan=False)
    tmp = path.with_suffix(".writing")
    tmp.write_text(data + "\n", encoding="utf-8", newline="\n")
    tmp.replace(path)


@contextmanager
def _exclusive(directory):
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / ".busy").open("a+b") as stream:
        try:
            if os.name == "nt":
                import msvcrt
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError("Notebook busy") from exc
        yield


def _read(directory, ident):
    if not isinstance(ident, str) or not ID.fullmatch(ident):
        raise ValueError("Invalid run ID")
    folder = directory / ident
    if folder.is_symlink() or (folder / "run.json").is_symlink():
        raise ValueError("Unsafe run directory")
    data = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    if data["id"] != ident:
        raise ValueError("Run identity mismatch")
    return data


def _list(directory):
    records = []
    for path in Path(directory).glob("*/run.json"):
        try:
            item = _read(Path(directory), path.parent.name)
            # Older archives did not expose generation. Preserve their original file contents.
            if isinstance(item.get("history"), list):
                item["generation"] = len(item["history"])
            records.append({k: item[k] for k in PUBLIC if k in item})
        except (OSError, KeyError, ValueError):
            continue
    return sorted(records, key=lambda row: row["created_at"], reverse=True)


def _recover(directory):
    for old in _list(directory):
        if old["status"] == "running":
            stale = _read(directory, old["id"])
            stale.update(status="failed", error="interrupted", summary="Interrupted attempt.")
            _store(directory / old["id"] / "run.json", stale)


def list_runs(directory):
    directory = Path(directory)
    records = _list(directory)
    if any(r["status"] == "running" for r in records):
        try:
            with _exclusive(directory):
                _recover(directory)
        except RuntimeError:
            return records
        return _list(directory)
    return records


def _parent(directory, parent_id, step, topic, route):
    if step not in prompts.FIELDS or topic not in engine.TOPICS:
        raise ValueError("Invalid step or topic")
    if step == "agent" and parent_id is not None or step == "researcher" and not parent_id:
        raise ValueError("Invalid parent")
    if parent_id is None:
        return {}
    parent = _read(directory, parent_id)
    if (parent["status"] != "complete" or parent["step"] not in {"agent", "scientist"}
            or parent["topic"] != topic or parent["route"] != route):
        raise ValueError("Choose a completed parent with the same topic and route")
    if step == "scientist" and len(parent["history"]) >= len(engine.SCHEDULE):
        raise ValueError("Collect a final report after the last generation")
    return parent


def _brief(record):
    return {k: record[k] for k in ("gain", "se", "year", "n", "reference_loss", "candidate_loss")}


def _prepare(rows, run, parent):
    history = parent.get("history", [])
    generation = len(history)
    boundary = engine.SCHEDULE[generation][0] if generation < len(engine.SCHEDULE) else engine.FINAL_YEAR
    summary = engine.profile([r for r in rows if r.year < boundary])
    context = {"active_policy": history[-1]["active"] if history else engine.FOUNDER}
    if parent.get("step") == "agent":
        context["question"] = parent["answer"]["question"]
    results, evidence = [], {}
    if run["step"] == "researcher" and generation == len(engine.SCHEDULE):
        results, evidence = engine.challenge(rows, history)
        context["final_scores"] = [_brief(x) | {"generation": x["checkpoint"]} for x in results]
    prior = [{"hypothesis": x["hypothesis"], "decision": x["decision"], "policy": x["proposed"],
              "gate": _brief(x["gate"]), "audit": _brief(x["audit"])} for x in history]
    prompt = prompts.prompt(run["step"], run["topic"], summary, prior, context)
    return prompt, summary, results, evidence


def _call(folder, step, prompt, complete, row):
    _store(folder / "request.txt", prompt)
    started = time.monotonic()
    row.update(started=utc(), total_tokens=None, input_tokens=None, output_tokens=None, cost_usd=None,
               actual_model=None, prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest())
    _store(folder / "usage.json", row)
    try:
        if complete is None and os.getenv("VENUS_EVIDENCE_QUEUE"):
            from . import bridge
            raw = bridge.request(row, prompt, prompts.FIELDS[step])
        elif complete is None:
            raw = desktop.request(row, prompt, prompts.FIELDS[step], evidence=True)
        else:
            raw = complete(prompt, prompts.FIELDS[step], row)
        if not raw or row.get("error"):
            raise ValueError("Incomplete call")
        row["answer_sha256"] = hashlib.sha256(raw.encode()).hexdigest()
        value = prompts.parse(step, raw)
        _store(folder / "response.json", value)
        row["valid_response"] = True
        return value
    finally:
        row.update(finished=utc(), seconds=round(time.monotonic() - started, 3))
        _store(folder / "usage.json", row)


def execute(directory: Path, step: str, topic: str, parent_id: str | None = None, *,
            complete=None, model=MODEL, admit=None):
    """Perform one bounded operation with immutable parents and a per-session writer lock."""
    route = "desktop" if complete is None else "free"
    if route == "desktop" and (model != MODEL or os.getenv("WEBUI_V2_MODE", "").lower() == "online"):
        raise ValueError("Unsupported desktop model")
    if route == "free" and step == "scientist":
        raise ValueError("Scientist requires local mode")
    directory = Path(directory)
    with _exclusive(directory):
        _recover(directory)
        parent = _parent(directory, parent_id, step, topic, route)
        rows, provenance = engine.load(topic)
        if parent and parent["snapshot"] != provenance["sha256"]:
            raise ValueError("Snapshot changed since the previous run")
        # Validate and take the writer lock before consuming a visitor's quota.
        if admit is not None:
            admit()
        ident = uuid.uuid4().hex
        folder = directory / ident
        folder.mkdir()
        run = dict(id=ident, step=step, topic=topic, parent_id=parent_id, route=route, model=model,
                   created_at=utc(), status="running", summary="", total_tokens=None,
                   snapshot=provenance["sha256"], history=parent.get("history", []))
        _store(folder / "run.json", run)
        usage = dict(route=route, requested=model, stage=step)
        failure = "preparation_failed"
        try:
            prompt, profile, final, predictions = _prepare(rows, run, parent)
            _store(folder / "protocol.json", {"schedule": engine.SCHEDULE, "founder": engine.FOUNDER,
                                             "probes": engine.BUDGET, "topic": topic, "step": step,
                                             "snapshot": run["snapshot"], "parent": parent_id})
            _store(folder / "snapshot.json", provenance)
            _store(folder / "evidence.json", {"profile": profile, "final": final})
            failure = "model_or_format_error"
            answer = _call(folder, step, prompt, complete, usage)
            run.update(answer=answer, profile=profile, final=final)
            failure = "evaluation_failed"
            if step == "scientist":
                spec = answer["program"]
                if spec in [engine.policy(engine.FOUNDER)] + [r["proposed"] for r in run["history"]]:
                    raise ValueError("Duplicate policy")
                result, predictions = engine.evaluate(rows, run["history"], spec)
                result.update(hypothesis=answer["hypothesis"], falsifier=answer["falsifier"])
                run["history"] = [*run["history"], result]
                run["decision"] = result["decision"]
                run["summary"] = (f"G{result['generation']} · {result['decision']} · "
                                  f"gate {result['gate']['gain']:+.5f}, audit {result['audit']['gain']:+.5f}. "
                                  + answer["hypothesis"])
            else:
                run["summary"] = answer["finding"] if step == "researcher" else answer["observation"]
            _store(folder / "predictions.json", predictions)
            last = (engine.FINAL_YEAR if final else engine.SCHEDULE[len(run["history"])-1][1]
                    if run["history"] else engine.SCHEDULE[0][0] - 1)
            _store(folder / "sources.csv", "year,source\n" + "\n".join(
                f"{r.year},https://europepmc.org/article/{r.id}" for r in rows if r.year <= last))
            _store(folder / "README.md", _markdown(run))
            run["status"] = "complete"
        except Exception as exc:
            code = usage.get("error")
            if code not in {"desktop_unavailable", "timeout", "unexpected_tool", "turn_failed",
                            "cli_failed", "unexpected_message", "invalid_event", "invalid_completion"}:
                code = failure
            if usage.get("model_unavailable"):
                code = "model_unavailable"
            run.update(status="failed", error=code, failure_type=type(exc).__name__,
                       summary="Attempt failed. The previous policy remains unchanged.")
        run.update(finished_at=utc(), total_tokens=usage.get("total_tokens"))
        run["generation"] = len(run["history"])
        _store(folder / "run.json", run)
        return {k: run[k] for k in PUBLIC if k in run}


def _markdown(run):
    def plain(value):
        return re.sub(r"([\\#\[\]*_!|])", r"\\\1", value)

    lines = ["# Literature evidence", "", f"**{run['topic'].replace('_', ' ')}** · {run['step']}",
             "", "## Quantitative evidence", ""]
    overall = run["profile"]["overall"]
    lines.append(f"Development records with a positive label: {overall['positive']} of {overall['n']}.")
    for h in run["history"]:
        lines += ["", f"### Generation {h['generation']} · {h['decision']}", "", plain(h["hypothesis"])]
        for stage in ("gate", "audit"):
            m = h[stage]
            lines.append(f"- {stage.title()} in {m['year']} with {m['n']} articles. "
                         f"Paired Brier gain {m['gain']:+.6f}, clustered SE {m['se']:.6f}.")
        lines.extend(["", "Proposed partitions: " + ", ".join(h["proposed"]["partitions"])])
    if run["final"]:
        lines += ["", "## Common held-out year", "", "|Policy|Brier loss|Gain over founder|Cluster SE|",
                  "|---|---:|---:|---:|"]
        for outcome in run["final"]:
            lines.append(f"|G{outcome['checkpoint']}|{outcome['candidate_loss']:.6f}|"
                         f"{outcome['gain']:+.6f}|{outcome['se']:.6f}|")
    else:
        lines.extend(["", "The final year has not been scored for this record."])
    lines += ["", "## Model commentary", ""]
    for k, value in run["answer"].items():
        if k != "program":
            lines += ["### " + k.replace("_", " ").title(), "", plain(value), ""]
    lines += ["## Scope and sources", "",
              "Positive paired gain means lower Brier loss. The gate uses the parent threshold. "
              "A nonpositive subsequent audit reverses a provisional change. "
              "This retrospective screen is exploratory. It does not establish causation or sustained improvement.",
              "", "The source list identifies articles from Europe PMC. "
              "Sampling details and the snapshot checksum are in snapshot.json. "
              "Open-access labels refer to the retrieval date. Journal clusters can recur across years.",
              "", f"Requested model: {run['model']}. Provider route: {run['route']}. "
              "Usage and any unknown billing fields are in usage.json."]
    return "\n".join(lines)


def bundle(directory, run_id):
    """Export exactly the selected lineage, never adjacent session files."""
    directory = Path(directory)
    data = io.BytesIO()
    manifest = {}
    with ZipFile(data, "w", ZIP_DEFLATED) as archive:
        seen = set()
        ident = run_id
        while ident:
            if ident in seen or len(seen) >= len(engine.SCHEDULE) + 2:
                raise ValueError("Invalid lineage")
            seen.add(ident)
            item = _read(directory, ident)
            if item["status"] == "running":
                raise RuntimeError("Notebook busy")
            for name in ARTIFACTS:
                path = directory / ident / name
                if path.is_file() and not path.is_symlink():
                    content = path.read_bytes()
                    member = name if ident == run_id else f"history/{ident}/{name}"
                    archive.writestr(member, content)
                    manifest[member] = hashlib.sha256(content).hexdigest()
            ident = item.get("parent_id")
        archive.writestr("manifest.json", json.dumps(manifest, sort_keys=True, indent=2))
    return data.getvalue()
