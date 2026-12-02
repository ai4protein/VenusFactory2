"""Trusted host catalog: scientific mode, executor and inference stay independent.

Clients select stable IDs, never endpoints, import paths or credentials. Catalog
readiness is static admission, not a claim of model or scientific conformance.
"""

from __future__ import annotations

import json
import os
import re
import tomllib
from dataclasses import dataclass, replace
from pathlib import Path

from .contracts import ModelBinding
from .free_catalog import free_routes, openrouter_only
from .registry import builtin_registry


@dataclass(frozen=True)
class ModelOption:
    id: str
    label: str
    binding: ModelBinding
    credential_toml: Path | None = None
    inference_controls: dict | None = None
    max_output_tokens: int | None = None
    protocols: tuple[str, ...] | None = None
    listed_by_default: bool = True

    def public(self):
        return {
            "id": self.id,
            "label": self.label,
            "provider": self.binding.provider,
            "model": self.binding.model,
            "protocol": self.binding.protocol,
            "free": free_model(self.binding),
            **({"inference_controls": dict(self.inference_controls)} if self.inference_controls is not None else {}),
        }


def resolve_credential(model, credential_toml=None):
    """Resolve only this binding; a legacy runtime's default model is irrelevant."""
    key = os.environ.get(model.credential_env)
    if key:
        return key
    if credential_toml:
        cfg = tomllib.loads(Path(credential_toml).read_text())
        provider = cfg.get("providers", {}).get(model.provider, {})
        if str(provider.get("base_url", "")).rstrip("/") != model.base_url.rstrip("/"):
            raise ValueError("Credential source endpoint differs from requested provider")
        key = provider.get("api_key")
        if isinstance(key, str) and key:
            return key
    raise ValueError("Selected model credential is unavailable")


def ready_default(harness, model_id, combinations, free_ids):
    """Keep the requested model when possible. Never select a paid fallback."""
    default = {"harness": harness, "model_id": model_id}
    candidates = [row for row in combinations if row["ready"] and
                  (row["model_id"] == model_id or row["model_id"] in free_ids)]
    if candidates:
        row = min(candidates, key=lambda pair: (pair["model_id"] != model_id, pair["harness"] != harness))
        return {"harness": row["harness"], "model_id": row["model_id"]}
    return default


class ExecutionCatalog:
    def __init__(self, root, default_profile, *, path=None, legacy_credential=None, registry=None, free_only=False, include_configured=False, include_unlisted=False):
        self.free_only = free_only
        self.hide_nonfree = include_configured and free_only
        self.registry = registry or builtin_registry()
        self.default_profile = default_profile
        self.models = {}
        self.enabled_harnesses = None
        configured_default = None
        if path is not None:
            data = json.loads(Path(path).read_text())
            if set(data) - {"models", "defaults", "harnesses"} or not isinstance(data["models"], list):
                raise ValueError("Invalid execution catalog")
            configured_default = data.get("defaults", {}).get(default_profile.mode)
            self.enabled_harnesses = data.get("harnesses", {}).get(default_profile.mode)
            known = {a.id for a in self.registry.specs()}
            if self.enabled_harnesses is not None and (not isinstance(self.enabled_harnesses, list) or not self.enabled_harnesses or any(h not in known for h in self.enabled_harnesses) or len(set(self.enabled_harnesses)) != len(self.enabled_harnesses)):
                raise ValueError("Invalid configured harnesses")
            for row in data["models"]:
                if set(row) - {"id", "label", "binding", "credential_toml", "inference_controls", "enabled", "pricing", "max_output_tokens", "protocols"}:
                    raise ValueError("Unknown model catalog field")
                mid = row["id"]
                if not isinstance(mid, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", mid) or mid in self.models:
                    raise ValueError("Invalid or duplicate model identity")
                bridge = row.get("credential_toml")
                bridge = (Path(root) / bridge).resolve() if bridge else None
                controls = row.get("inference_controls")
                if controls is not None:
                    if not isinstance(controls, dict) or set(controls) - {
                        "thinking",
                        "temperature",
                        "reasoning_effort",
                    }:
                        raise ValueError("Only explicit inference controls belong in a model option")
                    replace(default_profile.budget, **controls)
                    controls = dict(controls)
                ceiling = row.get('max_output_tokens')
                if ceiling is not None and (type(ceiling) is not int or ceiling < 1):
                    raise ValueError('Invalid model output limit')
                protocols = row.get('protocols')
                if protocols is not None and (not isinstance(protocols, list) or not protocols or any(p not in {'chat_completions', 'responses'} for p in protocols)):
                    raise ValueError('Invalid model protocols')
                self.models[mid] = ModelOption(mid, str(row["label"]), ModelBinding(**row["binding"]), bridge, controls,
                                               ceiling, tuple(protocols) if protocols is not None else None, row.get("enabled", True) is True)
        if include_configured:
            # Official endpoints are opt-in by model ID, never enabled by an
            # unrelated pre-existing API key or an example catalog placeholder.
            placeholders = {'openai-official', 'deepseek-official', 'google-official', 'alibaba-official'}
            self.models = {mid: m for mid, m in self.models.items() if mid not in placeholders}
            if not free_only and not openrouter_only():
                from .provider_config import configured_models
                for row in configured_models():
                    self.models[row['id']] = ModelOption(
                        row['id'], row['label'], row['binding'],
                        inference_controls={'thinking': None, 'temperature': 1.0, 'reasoning_effort': None},
                        max_output_tokens=row['max_output_tokens'],
                    )
        matching = [m.id for m in self.models.values() if m.binding == default_profile.model]
        if matching:
            self.default_model = matching[0]
        else:
            mid = "profile-default"
            if mid in self.models:
                raise ValueError("Reserved default model identity conflicts with catalog")
            self.models[mid] = ModelOption(
                mid,
                default_profile.model.model,
                default_profile.model,
                Path(legacy_credential) if legacy_credential else None,
            )
            self.default_model = mid

        if configured_default:
            if set(configured_default) != {"harness", "model_id"} or configured_default["model_id"] not in self.models or (self.enabled_harnesses is not None and configured_default["harness"] not in self.enabled_harnesses):
                raise ValueError("Invalid configured default")
            self.default_model = configured_default["model_id"]
            self.default_profile = replace(default_profile, harness=configured_default["harness"], model=self.models[self.default_model].binding)

        if include_configured and openrouter_only():
            routes, _ = free_routes(path, include_unlisted=True)
            allowed = {(route["model"], route["base_url"]) for route in routes}
            self.models = {
                mid: option for mid, option in self.models.items()
                if option.binding.provider == "openrouter"
                and (option.binding.model, option.binding.base_url.rstrip("/")) in allowed
            }
        if not include_unlisted:
            from .llm_policy import listed
            from mcp_tools.tools.capability_policy import CapabilityStore
            saved = CapabilityStore().rows()
            self.models = {mid: m for mid, m in self.models.items()
                           if listed(m.binding.model, m.binding.base_url, m.listed_by_default, rows=saved)}
            if self.default_model not in self.models:
                # Never silently fall back from an unpublished free model to a paid API.
                self.default_model = next((m.id for m in self.models.values() if free_model(m.binding)), "")

    def select(self, selection=None):
        selection = selection or {"harness": self.default_profile.harness, "model_id": self.default_model}
        if set(selection) != {"harness", "model_id"} or selection["model_id"] not in self.models:
            raise ValueError("Select a registered executor and model")
        if self.enabled_harnesses is not None and selection["harness"] not in self.enabled_harnesses:
            raise ValueError("Executor is disabled in the host configuration")
        model = self.models[selection["model_id"]]
        from .llm_policy import assert_listed
        assert_listed(model.binding.model, model.binding.base_url, model.listed_by_default)
        if selection["harness"] not in {s.id for s in self.registry.specs()}:
            raise ValueError("Unknown executor")
        budget = replace(self.default_profile.budget, **(model.inference_controls or {}))
        if model.max_output_tokens is not None:
            budget = replace(budget, output_tokens=min(budget.output_tokens, model.max_output_tokens))
        binding = model.binding
        # OpenRouter documents both protocols for the same exact free model.
        # The selected protocol is frozen before admission, never inferred in flight.
        if selection["harness"] in {"codex", "expert-codex"} and binding.provider in {"openrouter", "openai"}:
            binding = replace(binding, protocol="responses")
            budget = replace(budget, thinking=None, reasoning_effort=None)
        if model.protocols is not None and binding.protocol not in model.protocols:
            raise ValueError('Selected harness requires a protocol not enabled for this model')
        return replace(self.default_profile, harness=selection["harness"], model=binding, budget=budget), model

    def public(self, runtimes):
        combinations = []
        for option in self.models.values():
            for adapter in self.registry.specs():
                if self.enabled_harnesses is not None and adapter.id not in self.enabled_harnesses:
                    continue
                try:
                    profile, _ = self.select({"harness": adapter.id, "model_id": option.id})
                except ValueError:
                    reasons = ["execution_policy_incompatible"]
                else:
                    check = self.registry.preflight(profile, runtimes, include_runtime_digest=False)
                    reasons = list(check["reasons"])
                try:
                    resolve_credential(option.binding, option.credential_toml)
                except (OSError, ValueError, KeyError):
                    reasons.insert(0, "credential_unavailable")
                if self.free_only and not free_model(option.binding):
                    reasons.append("free_model_required")
                combinations.append(
                    {"harness": adapter.id, "model_id": option.id, "ready": not reasons, "reasons": reasons}
                )
        return {
            "mode": self.default_profile.mode,
            "default": ready_default(self.default_profile.harness, self.default_model, combinations,
                                     {m.id for m in self.models.values() if free_model(m.binding)}),
            "models": [m.public() for m in self.models.values() if not self.hide_nonfree or free_model(m.binding)],
            "harnesses": [
                {"id": s.id, "modes": list(s.modes), "protocols": list(s.protocols), "status": s.status}
                for s in self.registry.specs()
                if self.enabled_harnesses is None or s.id in self.enabled_harnesses
            ],
            "combinations": combinations,
            "readiness": "static_admission_not_live_conformance",
        }


def free_model(binding):
    from .free_catalog import configured_free
    return configured_free(binding.model, binding.base_url, binding.protocol)
