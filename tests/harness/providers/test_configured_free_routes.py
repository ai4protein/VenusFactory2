import json
from pathlib import Path
import pytest
from agent.harness.free_catalog import configured_free
from agent.harness.catalog import ExecutionCatalog
from agent.harness import Profile
from agent.rsi import model_access

def setup_config(tmp_path,monkeypatch):
    monkeypatch.setenv("VENUS_LLM_ROUTE_POLICY", "configured")
    binding={'provider':'custom','model':'free-science','base_url':'https://inference.example/v1','credential_env':'TEST_FREE_KEY'}
    data={'models':[{'id':'free-one','label':'Free science','binding':binding,'enabled':True,'pricing':{'input_per_million':0,'output_per_million':0},'max_output_tokens':4096,'protocols':['chat_completions']}],'defaults':{'science_agent':{'harness':'deepseek-harness','model_id':'free-one'}},'harnesses':{'science_agent':['kimi-code','deepseek-harness','codex','claude-code']}}
    path=tmp_path/'catalog.json';path.write_text(json.dumps(data));monkeypatch.setenv('VENUS_EXECUTION_CATALOG',str(path))
    policy=tmp_path/'access.json';policy.write_text(json.dumps({'schema':2,'policy_id':'fixture','catalog':'catalog.json'}));monkeypatch.setattr(model_access,'POLICY_PATH',policy)
    return path,data,binding

def test_routes_are_configurable_without_frontend_or_python_edits(tmp_path,monkeypatch):
    path,data,binding=setup_config(tmp_path,monkeypatch)
    assert configured_free('free-science',binding['base_url'],'chat_completions')
    assert model_access.authorize_model(model='free-science',base_url=binding['base_url'],protocol='chat_completions',output_tokens=100)['policy_id']=='fixture'
    with pytest.raises(model_access.ModelAccessDenied):model_access.authorize_model(model='paid',base_url=binding['base_url'],protocol='chat_completions',output_tokens=100)
    data['models'][0]['enabled']=False;path.write_text(json.dumps(data))
    assert not configured_free('free-science',binding['base_url'],'chat_completions')
    with pytest.raises(model_access.ModelAccessDenied):model_access.authorize_model(model='free-science',base_url=binding['base_url'],protocol='chat_completions',output_tokens=100)

def test_configured_harnesses_and_defaults(tmp_path,monkeypatch):
    path,data,binding=setup_config(tmp_path,monkeypatch)
    cat=ExecutionCatalog(tmp_path,Profile.from_dict({'mode':'science_agent','harness':'langgraph','model':binding}),path=path,free_only=True)
    assert cat.default_profile.harness=='deepseek-harness'
    assert cat.select()[0].harness=='deepseek-harness'
    with pytest.raises(ValueError):cat.select({'harness':'langgraph','model_id':'free-one'})
    assert cat.models['free-one'].public()['free'] is True

def test_paid_pricing_never_enables_a_model(tmp_path,monkeypatch):
    path,data,binding=setup_config(tmp_path,monkeypatch)
    data['models'][0]['pricing']['output_per_million']=0.01;path.write_text(json.dumps(data))
    assert not configured_free('free-science',binding['base_url'],'chat_completions')

@pytest.mark.parametrize("mode", ["online", "local"])
def test_default_web_modes_admit_only_openrouter_free(tmp_path, monkeypatch, mode):
    from agent.harness.free_catalog import DEFAULT_PATH, free_routes
    from agent.harness.llm_policy import route_key
    from mcp_tools.tools.capability_policy import CapabilityStore
    from backend.web_v2 import agent_execution, research_report
    from backend.web_v2.science_goals import ScienceGoalService

    monkeypatch.setenv("WEBUI_V2_MODE", mode)
    monkeypatch.setenv("VENUS_RUNTIME_ROOT", str(tmp_path))
    monkeypatch.delenv("VENUS_LLM_ROUTE_POLICY", raising=False)
    copied = json.loads(DEFAULT_PATH.read_text())
    copied["models"].append({
        "id": "dmx-glm4-free", "label": "Legacy free model",
        "binding": {"provider": "dmx", "model": "glm-4-flash", "base_url": "https://www.dmxapi.cn/v1"},
        "pricing": {"input_per_million": 0, "output_per_million": 0}, "max_output_tokens": 4096,
    })
    copied["models"].append({
        "id": "unverified-free", "label": "Mispriced catalog entry",
        "binding": {"provider": "openrouter", "model": "vendor/old-model:free",
                    "base_url": "https://openrouter.ai/api/v1"},
        "pricing": {"input_per_million": 0, "output_per_million": 1}, "max_output_tokens": 4096,
    })
    path = tmp_path / "private-catalog.json"
    path.write_text(json.dumps(copied))
    monkeypatch.setenv("VENUS_EXECUTION_CATALOG", str(path))
    monkeypatch.setenv("OPENAI_MODEL", "paid-model")
    monkeypatch.setenv("OPENAI_API_KEY", "test-only")
    monkeypatch.setenv("DMXAPI_API_KEY", "test-only")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-only")
    base_url = "https://openrouter.ai/api/v1"
    old = route_key("recursive/flint-v1.0:free", base_url)
    manual_off = "or-google-gemma-4-31b-it-free"
    disabled_key = route_key("google/gemma-4-31b-it:free", base_url)
    saved = {old: {"enabled": True}, disabled_key: {"enabled": False}}
    monkeypatch.setattr(CapabilityStore, "rows", lambda self: saved)
    routes, _ = free_routes()
    assert routes and all(r["base_url"] == "https://openrouter.ai/api/v1" and
                          r["model"].endswith(":free") for r in routes)
    for catalog in (agent_execution.catalog(), ScienceGoalService().execution_catalog()):
        assert catalog.models and all(option.binding.provider == "openrouter"
                                      for option in catalog.models.values())
        assert "unverified-free" not in catalog.models
        assert manual_off not in catalog.models
        assert "or-recursive-flint-v1-0-free" not in catalog.models
        assert "or-recursive-flint-v1-1-free" not in catalog.models
        assert catalog.default_model in catalog.models
    assert research_report.model_option(agent_execution.catalog().default_model)[0].binding.provider == "openrouter"
    with pytest.raises(ValueError):
        research_report.model_option("or-recursive-flint-v1-0-free")
    saved[route_key("recursive/flint-v1.1:free", base_url)] = {"enabled": True}
    assert research_report.model_option("or-recursive-flint-v1-1-free")[0].binding.model == "recursive/flint-v1.1:free"
    with pytest.raises(ValueError):
        research_report.model_option("dmx-glm4-free")
    with pytest.raises(model_access.ModelAccessDenied):
        model_access.authorize_model(model="glm-4-flash", base_url="https://www.dmxapi.cn/v1",
                                     protocol="chat_completions", output_tokens=128)
