"""Immutable, session-scoped evidence. A failed attempt remains a terminal record."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import time
import uuid
from zipfile import ZIP_DEFLATED, ZipFile

from ..literature_fallback import desktop
from . import adaptive, credit, engine, feedback, prompts

MODEL = "gpt-6.3-astra"
ID = re.compile(r"[0-9a-f]{32}")
ARTIFACTS = ("run.json", "protocol.json", "response.json", "evidence.json", "predictions.json",
             "usage.json", "README.md", "snapshot.json", "sources.csv", "request.txt")
PUBLIC = ("id", "step", "topic", "route", "model", "created_at", "status", "summary",
          "total_tokens", "parent_id", "error", "decision", "generation", "governor", "decision_reason",
          "feedback_year", "feedback_label")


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


def diagnostic(directory, run_id):
    """Review one original decision on demand. Never advance an alternative lineage."""
    try:
        run = _read(Path(directory), run_id)
    except (TypeError, KeyError) as exc:
        raise ValueError("Invalid notebook record") from exc
    if (run.get("route"), run.get("step"), run.get("status")) != ("desktop", "scientist", "complete"):
        raise ValueError("Expected a completed desktop Scientist run")
    if run.get("governor", adaptive.ORIGINAL) != adaptive.ORIGINAL:
        raise ValueError("Only the original rule supports this review")
    history = run.get("history")
    if not isinstance(history, list) or not 1 <= len(history) <= len(engine.SCHEDULE):
        raise ValueError("Invalid notebook history")
    try:
        # Validate the actual lineage, including reversals. No feedback-series
        # schedule, alternative parents or subsequent holdout outcomes are used.
        prior, trial = history[:-1], history[-1]
        active = engine.FOUNDER
        for generation, entry in enumerate(history, 1):
            gate, audit = entry["gate"], entry["audit"]
            if (entry["generation"] != generation or entry["parent"] != active
                    or (gate["year"], audit["year"]) != engine.SCHEDULE[generation - 1]
                    or any(not math.isfinite(s["gain"]) or not math.isfinite(s["se"]) or s["se"] < 0
                           for s in (gate, audit))):
                raise ValueError("Incompatible trial history")
            action = engine.decide(gate, audit, active["threshold"])
            if action == "accept":
                active = engine.policy(entry["proposed"])
            if entry["decision"] != action or entry["active"] != active:
                raise ValueError("Inconsistent recorded decision")

        decision = trial["decision"]
        proposal = engine.policy(trial["proposed"])
        years = engine.SCHEDULE[len(prior)]
        rows, source = engine.load(run["topic"])
        if (run["snapshot"] != source["sha256"] or run["decision"] != decision
                or proposal != engine.policy(run["answer"]["program"])):
            raise ValueError("Incompatible record or snapshot")
        rule = feedback.margins(prior)
        parent = feedback.current(prior)
        gate, audit = [feedback.measure([r for r in rows if r.year <= year], year, parent, proposal)
                       for year in years]
        for actual, recorded in ((gate, trial["gate"]), (audit, trial["audit"])):
            if (any(actual[k] != recorded[k] for k in ("year", "n", "journals"))
                    or any(not math.isclose(actual[k], recorded[k], abs_tol=1e-14, rel_tol=1e-10)
                           for k in ("gain", "se"))):
                raise ValueError("Replay differs from the record")
        action, reason = adaptive.choose(gate, audit, rule)
        return {"run_id": run_id, "recorded": decision, "action": action, "reason": reason,
                "gate_year": years[0], "audit_year": years[1], "gate_z": rule["gate_z"],
                "audit_z": rule["audit_z"], "positive_gates": rule["positive_gates"],
                "misses": rule["misses"]}
    except (KeyError, TypeError, AttributeError, ArithmeticError) as exc:
        raise ValueError("Incomplete review evidence") from exc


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


def _prepare(rows, run, parent, *, learning=None):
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
    mode = run.get("governor", adaptive.ORIGINAL)
    if mode == adaptive.VERSION:
        context.update(governor=adaptive.VERSION, margins=feedback.margins(history))
        for record, trial in zip(prior, history, strict=True):
            record.update(reason=trial["reason"], worst_drop=trial["audit"]["worst_drop"])
    elif mode == credit.VERSION:
        context["governor"] = credit.VERSION
        if run["step"] == "scientist":
            context["learning"] = learning if learning is not None else adaptive.learning_context(rows, history)
        for record, trial in zip(prior, history, strict=True):
            record.update(reason=trial["reason"], learning=trial["learning"])
    prompt = prompts.prompt(run["step"], run["topic"], summary, prior, context)
    if mode in (adaptive.VERSION, credit.VERSION):
        prompt = adaptive.describe(prompt, run["step"], mode)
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
        mode = adaptive.select(parent, route)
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
                   snapshot=provenance["sha256"], history=parent.get("history", []), governor=mode)
        _store(folder / "run.json", run)
        usage = dict(route=route, requested=model, stage=step)
        failure = "preparation_failed"
        try:
            learning = (adaptive.learning_context(rows, run["history"])
                        if mode == credit.VERSION and step == "scientist" else None)
            prompt, profile, final, predictions = _prepare(rows, run, parent, learning=learning)
            _store(folder / "protocol.json", {"schedule": engine.SCHEDULE, "founder": engine.FOUNDER,
                                             "probes": engine.BUDGET, "topic": topic, "step": step,
                                             "snapshot": run["snapshot"], "parent": parent_id, "governor": mode})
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
                result, predictions = adaptive.evaluate(rows, run["history"], spec, mode, learning=learning)
                result.update(hypothesis=answer["hypothesis"], falsifier=answer["falsifier"])
                run["history"] = [*run["history"], result]
                run["decision"] = result["decision"]
                run["summary"] = (f"G{result['generation']} · {result['decision']} · "
                                  f"gate {result['gate']['gain']:+.5f}, audit {result['audit']['gain']:+.5f}. "
                                  + answer["hypothesis"])
                if mode in (adaptive.VERSION, credit.VERSION):
                    run["decision_reason"] = result["reason"]
                if learning and learning["released"]:
                    observation = learning["released"][-1]
                    run.update(feedback_year=observation["year"], feedback_label=observation["label"])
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
    if run.get("governor") == credit.VERSION:
        lines.extend(["", "This study uses delayed feedback. A later gate can use the comparison of an "
                      "earlier proposal with its parent in the year after its audit, only once that year "
                      "has ended. Here only G1 can inform G3 this way. The final held-out year never "
                      "updates the policy."])
    for h in run["history"]:
        lines += ["", f"### Generation {h['generation']} · {h['decision']}", "", plain(h["hypothesis"])]
        for stage in ("gate", "audit"):
            m = h[stage]
            lines.append(f"- {stage.title()} in {m['year']} with {m['n']} articles. "
                         f"Paired Brier gain {m['gain']:+.6f}, clustered SE {m['se']:.6f}.")
        if "rule" in h:
            lines.append(f"- Adaptive decision {h['reason'].replace('_', ' ')}. "
                         f"Gate margin {h['rule']['gate_z']:.3f} SE, "
                         f"audit margin {h['rule']['audit_z']:.3f} SE. "
                         f"Minimum audit gain after omitting one journal {h['audit']['worst_drop']:+.6f}.")
        if "learning" in h:
            learning = h["learning"]
            for obs in learning["released"]:
                finding = {
                    "correct": "This sample supported the earlier decision.",
                    "tie": "The two strategies tied on this sample.",
                    "false_accept": "The accepted proposal underperformed its parent on this sample.",
                    "false_reject": "The rejected proposal outperformed its parent on this sample.",
                    "false_rollback": "The proposal that was rolled back outperformed its parent on this sample.",
                }[obs["label"]]
                lines.append(f"- G{obs['generation']} follow-up in {obs['year']}. Paired gain "
                             f"{obs['gain']:+.6f}, clustered SE {obs['se']:.6f}. {finding}")
            lines.append(f"- Gate adjustment {learning['gate_offset']:+.6f}. "
                         f"Audit adjustment {learning['audit_offset']:+.6f}. "
                         + {"credit_gate": "The adjusted gate score did not exceed zero.",
                            "credit_audit": "The adjusted audit score did not exceed zero.",
                            "credit_gain": "Neither stage showed a positive gain.",
                            "credit_passed": "Both adjusted scores passed and at least one stage showed a gain."
                            }[h["reason"]])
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
    rule = ("The gate subtracts the inherited threshold divided by one plus that threshold. "
            "Gate and audit scores use gain divided by absolute gain plus clustered SE and a numerical floor. "
            "Both adjusted scores must be positive and at least one stage must show positive gain. "
            if run.get("governor") == credit.VERSION else
            "The gate respects the parent threshold. A nonpositive audit reverses a provisional change. "
            "Adaptive decisions also check uncertainty and sensitivity to individual journals. ")
    lines += ["## Scope and sources", "",
              "Positive paired gain means lower Brier loss. " + rule +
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
