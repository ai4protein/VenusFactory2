"""Admission and frozen inference identity for native Web Agent adapters."""

from __future__ import annotations

import json
import os
from dataclasses import replace
from pathlib import Path

from agent.harness import Profile
from agent.harness.catalog import ExecutionCatalog, free_model, ready_default, resolve_credential
from agent.harness.contracts import digest
from agent.harness.free_catalog import openrouter_only
from agent.harness.installation import default_runtimes
from agent.harness.runtime_binding import bind_runtime
from agent.harness.provider_config import online

ROOT = Path(__file__).resolve().parents[2]
WEB_HARNESSES = {"kimi-code", "langgraph", "deepseek-harness", "codex", "claude-code"}


def catalog(*, for_admin=False):
    profile = Profile.from_dict(json.loads((ROOT / "configs/harness/free_science_goal.json").read_text()))
    profile = replace(
        profile,
        mode="science_agent",
        required_controls=("request_gateway", "events"),
        budget=replace(profile.budget, thinking="disabled", output_tokens=4096),
    )
    path = Path(os.environ.get("VENUS_EXECUTION_CATALOG") or ROOT / "configs/harness/free_execution_catalog.json")
    return ExecutionCatalog(ROOT, profile, path=path, free_only=online() and not for_admin, include_configured=True, include_unlisted=for_admin)


def runtime_paths():
    return default_runtimes(ROOT)


def options():
    cat = catalog()
    public = cat.public(runtime_paths())
    names = {
        "kimi-code": "Kimi Code",
        "deepseek-harness": "DeepSeek Harness",
        "codex": "Codex",
        "claude-code": "Claude Code",
    }
    combinations = [c for c in public["combinations"] if c["harness"] in names]
    harnesses = []
    for name, label in names.items():
        if cat.enabled_harnesses is not None and name not in cat.enabled_harnesses:
            continue
        pairs = [c for c in combinations if c["harness"] == name]
        installed = any("runtime_missing" not in c["reasons"] for c in pairs)
        harnesses.append(
            {
                "id": name,
                "label": label,
                "ready": installed,
                "model_catalog": "shared",
                "reason": None if installed else "runtime_missing",
            }
        )
    models = [
        {**m, "ready": any(c["ready"] for c in combinations if c["model_id"] == m["id"])} for m in public["models"]
    ]
    return {
        "default": ready_default(cat.default_profile.harness, cat.default_model, combinations,
                                 {m["id"] for m in models if m.get("free")}),
        "models": models,
        "harnesses": harnesses,
        "combinations": combinations,
        "shared_default_model": cat.default_model,
        "readiness": public["readiness"],
    }


def admit(state, selection=None):
    """Return a frozen binding; never migrate a conversation or read client paths."""
    saved = state.get("agent_execution")
    if saved:
        payload = {k: v for k, v in saved.items() if k != "sha256"}
        if saved.get("sha256") != digest(payload):
            raise ValueError("Stored Agent execution binding changed")
        if selection is not None and selection != saved["selection"]:
            raise ValueError("Start a new conversation to change its execution profile")
        profile = Profile.from_dict(saved["profile"])
        from agent.harness.llm_policy import assert_listed
        assert_listed(profile.model.model, profile.model.base_url)
        if profile.harness not in WEB_HARNESSES or profile.mode != "science_agent":
            raise ValueError("Unsupported stored Agent profile")
        if (online() or openrouter_only()) and not free_model(profile.model):
            raise ValueError("Select a free model in a new conversation")
        key = resolve_credential(profile.model, saved.get("credential_toml"))
        pin = bind_runtime(profile.harness, {} if saved.get("runtime") else runtime_paths(), saved.get("runtime"))
        if pin is not None and "runtime" not in saved:
            payload["runtime"] = pin
            saved = {**payload, "sha256": digest(payload)}
        return saved, key
    migrating = selection is None
    if migrating:
        defaults = options()
        chosen = defaults["default"]
        free_ids = {m["id"] for m in defaults["models"] if m.get("free")}
        ready = [p for p in defaults["combinations"] if p["ready"] and p["harness"] != "langgraph" and p["model_id"] in free_ids]
        if not ready: raise ValueError("Choose a configured model and harness for a new conversation")
        selection = chosen if any(p["harness"] == chosen["harness"] and p["model_id"] == chosen["model_id"] for p in ready) else {k:ready[0][k] for k in ("harness","model_id")}
    if not selection or set(selection) != {"harness", "model_id"} or selection["harness"] not in WEB_HARNESSES:
        raise ValueError("Selected Web Agent adapter is unavailable")
    if not migrating and any(row.get("role") == "user" for row in state.get("history", [])):
        raise ValueError("Start a new conversation to choose an Agent harness")
    profile, model = catalog().select(selection)
    if (online() or openrouter_only()) and not free_model(profile.model):
        raise ValueError("Select a free model")
    paths = runtime_paths()
    if not catalog().registry.preflight(profile, paths, include_runtime_digest=False)["ready"]:
        raise ValueError("Selected harness and model are unavailable")
    key = resolve_credential(profile.model, model.credential_toml)
    binding = {
        "selection": dict(selection),
        "profile": profile.public(),
        "credential_toml": str(model.credential_toml) if model.credential_toml else None,
    }
    pin = bind_runtime(profile.harness, paths)
    if pin is not None:
        binding["runtime"] = pin
    binding["sha256"] = digest(binding)
    return binding, key


def public_execution(state):
    binding = state.get("agent_execution")
    if not binding:
        return None
    model = binding["profile"]["model"]
    return {
        **binding["selection"],
        "provider": model["provider"],
        "model": model["model"],
        "profile_sha256": binding["sha256"],
        "harness_version": (binding.get("runtime") or {}).get("version"),
    }
