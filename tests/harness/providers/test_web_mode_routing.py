"""Offline web admission. Every executable in this file is a --version fixture."""

import json
from types import SimpleNamespace

import pytest

from agent.harness import Profile
from agent.harness.llm_policy import route_key
from backend.web_v2 import agent_execution, research_report
from backend.web_v2.research_review_binding import ReviewerBindingUnavailable, bind_payload
from backend.web_v2.science_goals import ScienceGoalService
from mcp_tools.tools.capability_policy import CapabilityStore

HARNESS = ("kimi-code", "deepseek-harness", "codex")


@pytest.fixture
def routes(tmp_path, monkeypatch, native_harness_paths):
    """Use a deliberately paid-first catalog and provider-specific test keys."""
    from agent.harness import provider_config

    monkeypatch.setenv("WEBUI_V2_MODE", "local")
    monkeypatch.setenv("VENUS_RUNTIME_ROOT", str(tmp_path))
    monkeypatch.setenv("VENUS_LLM_ROUTE_POLICY", "configured")
    monkeypatch.setattr(provider_config, "configured_models", lambda: [])
    saved = {}
    monkeypatch.setattr(CapabilityStore, "rows", lambda self: saved)
    root = tmp_path / "configs" / "harness"
    root.mkdir(parents=True)
    models = []
    for provider, label, url in (
        ("paid", "paid-model", "https://paid.example/v1"),
        ("dmx", "local-fixture", "https://www.dmxapi.cn/v1"),
        ("openrouter", "test/fixture:free", "https://openrouter.ai/api/v1"),
    ):
        key = f"FIXTURE_{provider.upper()}_KEY"
        monkeypatch.setenv(key, f"token-{provider}")
        models.append({
            "id": provider, "label": label,
            "binding": {"provider": provider, "model": label, "base_url": url, "credential_env": key},
            "pricing": {"input_per_million": 0, "output_per_million": int(provider == "paid")},
            "max_output_tokens": 2048,
            "protocols": ["chat_completions", "responses"] if provider == "openrouter" else ["chat_completions"],
        })
    path = root / "catalog.json"
    path.write_text(json.dumps({
        "models": models,
        "defaults": {
            "science_agent": {"harness": "kimi-code", "model_id": "openrouter"},
            "science_expert": {"harness": "expert-codex", "model_id": "dmx"},
        },
        "harnesses": {"science_agent": HARNESS, "science_expert": ["expert-" + h for h in HARNESS]},
    }))
    monkeypatch.setenv("VENUS_EXECUTION_CATALOG", str(path))
    (root / "free_science_goal.json").write_text(json.dumps({
        "mode": "science_expert", "harness": "expert-codex", "model": models[-1]["binding"],
    }))
    monkeypatch.setattr(agent_execution, "ROOT", tmp_path)
    paths = native_harness_paths("1.2.3")
    monkeypatch.setattr(agent_execution, "runtime_paths", lambda: paths)
    service = ScienceGoalService(root=tmp_path, drivers={"fixture": object()})
    monkeypatch.setattr(service, "runtime_paths", lambda: paths)
    return SimpleNamespace(service=service, saved=saved, paths=paths)


@pytest.mark.parametrize("harness", HARNESS)
@pytest.mark.parametrize("provider", ["openrouter", "dmx"])
def test_free_route_admission_and_resume_across_modes(routes, harness, provider):
    selection = {"harness": harness, "model_id": provider}
    expert = {"harness": "expert-" + harness, "model_id": provider}
    agent, key = agent_execution.admit({}, selection)
    state = {"agent_execution": json.loads(json.dumps(agent))}
    resumed, resumed_key = agent_execution.admit(state)
    assert resumed["sha256"] == agent["sha256"] and resumed_key == key
    profile = Profile.from_dict(agent["profile"])
    catalog = routes.service.execution_catalog()
    scientist, option = catalog.select(expert)
    assert catalog.public(routes.paths)["default"] == {"harness": "expert-codex", "model_id": "dmx"}
    assert agent_execution.options()["default"] == {"harness": "kimi-code", "model_id": "openrouter"}
    assert routes.service.admission(scientist) == agent["runtime"]
    assert profile.mode == "science_agent" and scientist.mode == "science_expert"
    assert profile.harness == harness and scientist.harness == expert["harness"]
    assert profile.model == scientist.model and profile.model.provider == provider
    assert profile.budget.output_tokens == scientist.budget.output_tokens == 2048
    expected = "responses" if (harness, provider) == ("codex", "openrouter") else "chat_completions"
    assert profile.model.protocol == expected
    writer, writer_key = research_report.model_option(provider)
    assert writer == option and writer.binding.protocol == "chat_completions"
    assert writer_key == key == f"token-{provider}"
    reviewer = bind_payload({"model_id": provider})
    assert reviewer["reviewer_binding"]["route"]["provider"] == provider
    assert key not in json.dumps([agent, reviewer])
    with pytest.raises(ValueError, match="new conversation"):
        agent_execution.admit(state, {**selection, "model_id": "dmx" if provider == "openrouter" else "openrouter"})
    # Revocation applies even to saved sessions. No substitution of the other ready route.
    routes.saved[route_key(profile.model.model, profile.model.base_url)] = {"enabled": False}
    with pytest.raises(ValueError, match="unpublished"):
        agent_execution.admit(state)
    with pytest.raises(ValueError, match="unpublished"):
        routes.service.admission(scientist, saved_runtime=agent["runtime"])
    with pytest.raises(ValueError, match="configured model"):
        research_report.model_option(provider)
    with pytest.raises(ReviewerBindingUnavailable):
        bind_payload(reviewer)


def test_researcher_default_skips_ready_paid_route_when_keys_disappear(routes, monkeypatch):
    monkeypatch.setattr(research_report.public_services, "options", lambda: [])
    monkeypatch.setattr(research_report.research_predictions, "options", lambda: [])
    monkeypatch.setattr(research_report.web_provider, "search_options", lambda *_: {})
    monkeypatch.delenv("FIXTURE_OPENROUTER_KEY")
    assert research_report.model_options()["default_model"] == "dmx"
    assert agent_execution.admit({})[0]["selection"]["model_id"] == "dmx"
    monkeypatch.delenv("FIXTURE_DMX_KEY")
    assert research_report.model_options()["default_model"] == ""
    assert research_report.model_option("paid")[1] == "token-paid"
    with pytest.raises(ValueError, match="configured model"):
        agent_execution.admit({})


def test_explicit_local_paid_selection_does_not_override_reviewer_or_default_policy(routes, monkeypatch):
    agent, key = agent_execution.admit({}, {"harness": "codex", "model_id": "paid"})
    assert key == "token-paid"
    scientist, _ = routes.service.execution_catalog().select({"harness": "expert-codex", "model_id": "paid"})
    assert routes.service.admission(scientist) == agent["runtime"]
    with pytest.raises(ReviewerBindingUnavailable):
        bind_payload({"model_id": "paid"})
    report = bind_payload({"model_id": "paid", "reviewer_model_id": "dmx"})
    assert report["model_id"] == "paid" and report["reviewer_model_id"] == "dmx"

    # Restoring the default operator policy also affects frozen sessions.
    monkeypatch.delenv("VENUS_LLM_ROUTE_POLICY")
    with pytest.raises(ValueError, match="free model"):
        agent_execution.admit({"agent_execution": agent})
    with pytest.raises(ValueError, match="free model"):
        routes.service.admission(scientist, saved_runtime=agent["runtime"])
    with pytest.raises(ReviewerBindingUnavailable):
        bind_payload(report)
    assert {m["id"] for m in agent_execution.options()["models"]} == {"openrouter"}
