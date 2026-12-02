"""model-config.yaml is re-read every call and supports multiple endpoints."""
import os
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))

from agent.model_config import load_model_config, runtime_model_public_fields


@pytest.fixture
def config_file(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("VENUS_LLM_ROUTE_POLICY", "configured")
    path = tmp_path / "model-config.yaml"
    monkeypatch.setenv("VENUS_MODEL_CONFIG", str(path))
    return path


def test_example_defaults_to_openrouter_and_preserves_private_endpoints():
    example = Path(__file__).resolve().parents[2] / "model-config.yaml.example"
    raw = yaml.safe_load(example.read_text(encoding="utf-8"))
    assert raw["active"] == "openrouter"
    assert raw["endpoints"]["openrouter"]["model"].endswith(":free")
    endpoints = raw["endpoints"]
    assert set(endpoints) >= {"dmx", "gpt", "claude"}
    assert endpoints["claude"]["api_compatible"] == "anthropic"
    assert endpoints["gpt"]["base_url"].startswith("https://api.openai.com")
    assert endpoints["dmx"]["base_url"] == "https://www.dmxapi.cn/v1"


def test_switch_active_endpoint(config_file: Path):
    config_file.write_text(
        yaml.safe_dump(
            {
                "active": "claude",
                "endpoints": {
                    "dmx": {
                        "model": "glm-4-flash",
                        "base_url": "https://www.dmxapi.cn/v1",
                        "api_compatible": "openai",
                        "api_key_env": "DMXAPI_API_KEY",
                    },
                    "claude": {
                        "model": "claude-3-7-sonnet-20250219",
                        "label": "Claude",
                        "provider": "anthropic",
                        "base_url": "https://api.anthropic.com/v1",
                        "api_compatible": "anthropic",
                        "api_key_env": "ANTHROPIC_API_KEY",
                    },
                    "gpt": {
                        "model": "gpt-4o",
                        "base_url": "https://api.openai.com/v1",
                        "api_compatible": "openai",
                        "api_key_env": "OPENAI_API_KEY",
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    cfg = load_model_config()
    assert cfg.endpoint_id == "claude"
    assert cfg.model == "claude-3-7-sonnet-20250219"
    assert cfg.base_url == "https://api.anthropic.com/v1"
    assert cfg.api_compatible == "anthropic"
    assert set(cfg.endpoint_ids()) == {"dmx", "claude", "gpt"}


def test_reload_picks_up_model_and_base_url(config_file: Path):
    config_file.write_text(
        "active: dmx\nendpoints:\n  dmx:\n    model: glm-4-flash\n    base_url: https://www.dmxapi.cn/v1\n",
        encoding="utf-8",
    )
    first = load_model_config()
    assert first.model == "glm-4-flash"
    assert first.base_url == "https://www.dmxapi.cn/v1"

    config_file.write_text(
        "active: gpt\nendpoints:\n  gpt:\n    model: gpt-4o-mini\n    base_url: https://api.openai.com/v1\n",
        encoding="utf-8",
    )
    second = load_model_config()
    assert second.endpoint_id == "gpt"
    assert second.model == "gpt-4o-mini"
    assert second.base_url == "https://api.openai.com/v1"


def test_legacy_flat_file_still_works(config_file: Path):
    config_file.write_text(
        "model: glm-4-flash\nbase_url: https://www.dmxapi.cn/v1\nprovider: dmx\napi_compatible: openai\n",
        encoding="utf-8",
    )
    cfg = load_model_config()
    assert cfg.model == "glm-4-flash"
    assert cfg.provider == "dmx"
    assert cfg.base_url == "https://www.dmxapi.cn/v1"


def test_public_fields_hide_secrets(config_file: Path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-secret-should-not-leak")
    config_file.write_text(
        "active: gpt\nendpoints:\n  gpt:\n    model: gpt-4o\n    base_url: https://api.openai.com/v1\n    api_key_env: OPENAI_API_KEY\n    api_key: sk-inline-secret\n",
        encoding="utf-8",
    )
    public = runtime_model_public_fields()
    blob = yaml.safe_dump(public)
    assert "sk-secret-should-not-leak" not in blob
    assert "sk-inline-secret" not in blob
    assert public["runtime_endpoint"] == "gpt"
    assert public["runtime_endpoints"][0]["has_key"] is True

def test_strict_route_ignores_stale_dmx_configuration(config_file, monkeypatch):
    from agent.model_config import DEFAULT_MODEL, apply_to_llm
    from agent.model_registry import get_default_model_id, resolve_endpoint
    from config import LLMConfig
    from types import SimpleNamespace

    monkeypatch.setenv("VENUS_LLM_ROUTE_POLICY", "openrouter_free")
    monkeypatch.setenv("CHAT_BASE_URL", "https://www.dmxapi.cn/v1")
    monkeypatch.setenv("CHAT_MODEL_NAME", "glm-4-flash")
    monkeypatch.setenv("CHAT_API_KEY", "unrelated-test-key")
    monkeypatch.setenv("OPENAI_API_KEY", "unrelated-test-key")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    config_file.write_text("model: glm-4-flash\nbase_url: https://www.dmxapi.cn/v1\n")
    assert get_default_model_id() == LLMConfig.from_env().model_name == DEFAULT_MODEL
    assert resolve_endpoint(DEFAULT_MODEL).api_key == ""
    llm = SimpleNamespace(model_name=DEFAULT_MODEL, api_key="previous-provider")
    apply_to_llm(llm)
    assert llm.api_key == ""
    with pytest.raises(ValueError, match="free OpenRouter"):
        resolve_endpoint("glm-4-flash")


def test_strict_summary_and_chat_validate_final_request(config_file, monkeypatch):
    from agent.model_config import DEFAULT_MODEL, prepare_chat_payload
    from agent.rsi.engine.openrouter_policy import BASE_URL
    from mcp_tools.common import llm_helpers

    monkeypatch.setenv("VENUS_LLM_ROUTE_POLICY", "openrouter_free")
    assert llm_helpers.summary_models() == {DEFAULT_MODEL: DEFAULT_MODEL}
    payload = {"model": DEFAULT_MODEL, "messages": [{"role": "user", "content": "OK"}]}
    assert prepare_chat_payload(BASE_URL, payload)["provider"]["max_price"]["prompt"] == 0
    with pytest.raises(ValueError, match="free OpenRouter"):
        prepare_chat_payload("https://www.dmxapi.cn/v1", payload)
    with pytest.raises(ValueError, match="free OpenRouter"):
        llm_helpers.call_llm_api(llm_helpers.LLMConfig("fixture", "old", BASE_URL, "paid"), "OK")



@pytest.mark.parametrize(("base_url", "key_env"), [
    ("https://api.openai.com/v1", "OPENAI_API_KEY"),
    ("https://api.deepseek.com/v1", "DEEPSEEK_API_KEY"),
    ("https://www.dmxapi.cn/v1", "DMXAPI_API_KEY"),
    ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
])
def test_legacy_private_keys_match_destination(base_url, key_env, config_file, monkeypatch):
    from agent.model_config import endpoint_api_key
    from config import LLMConfig

    monkeypatch.delenv("CHAT_API_KEY", raising=False)
    monkeypatch.setenv("CHAT_BASE_URL", base_url)
    for name in ("OPENAI_API_KEY", "DEEPSEEK_API_KEY", "DMXAPI_API_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.setenv(name, "test-" + name)
    assert LLMConfig.from_env().api_key == "test-" + key_env
    assert endpoint_api_key("https://unconfigured.example/v1", load_model_config()) == ""



@pytest.mark.parametrize("cost", [0, 1])
def test_openrouter_summary_uses_chat_protocol_and_verifies_cost(monkeypatch, cost):
    import json
    from requests import Response
    from agent.rsi.engine.openrouter_policy import BASE_URL
    from mcp_tools.common import llm_helpers

    model = "google/gemma-4-26b-a4b-it:free"
    monkeypatch.setenv("VENUS_LLM_ROUTE_POLICY", "openrouter_free")

    def post(url, **kwargs):
        assert url == BASE_URL + "/chat/completions"
        assert kwargs["headers"]["Authorization"] == "Bearer example"
        assert kwargs["json"]["provider"]["max_price"]["completion"] == 0
        reply = Response()
        reply.status_code = 200
        reply._content = json.dumps({"model": model, "usage": {"cost": cost},
                                     "choices": [{"message": {"content": "OK"}}]}).encode()
        return reply

    monkeypatch.setattr(llm_helpers.requests, "post", post)
    answer = llm_helpers.call_llm_api(llm_helpers.LLMConfig("example", "Gemini", BASE_URL, model), "test")
    if cost:
        assert "zero billed cost" in answer
    else:
        assert answer == "OK"


def test_configured_native_gemini_summary(monkeypatch):
    from requests import Response
    from mcp_tools.common import llm_helpers

    monkeypatch.setenv("VENUS_LLM_ROUTE_POLICY", "configured")
    base = "https://generativelanguage.googleapis.com/v1beta"

    def post(url, **kwargs):
        assert url == base + "/models/gemini-test:generateContent"
        assert kwargs["headers"]["x-goog-api-key"] == "example"
        assert "contents" in kwargs["json"]
        reply = Response()
        reply.status_code = 200
        reply._content = b'{"candidates":[{"content":{"parts":[{"text":"OK"}]}}]}'
        return reply

    monkeypatch.setattr(llm_helpers.requests, "post", post)
    answer = llm_helpers.call_llm_api(llm_helpers.LLMConfig("example", "Gemini", base, "gemini-test"), "test")
    assert answer == "OK"
