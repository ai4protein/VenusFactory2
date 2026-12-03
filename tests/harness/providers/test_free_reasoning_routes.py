import json
from pathlib import Path

import pytest

from agent.harness.catalog import ExecutionCatalog
from agent.harness.contracts import Budget, ModelBinding, Profile


@pytest.mark.parametrize("mode,harness", [
    ("science_agent", "kimi-code"), ("science_agent", "deepseek-harness"),
    ("science_expert", "expert-kimi-code"), ("science_expert", "expert-deepseek-harness"),
])
def test_free_reasoning_models_preserve_mandatory_thinking(mode, harness, tmp_path):
    path = Path(__file__).resolve().parents[3] / "configs/harness/free_execution_catalog.json"
    base = Profile(mode, harness, ModelBinding("dmx", "unisound-u2-flash", "https://www.dmxapi.cn/v1"),
                   Budget(thinking="disabled"))
    data = json.loads(path.read_text())
    row = dict(data["models"][0], id="fixture-reasoner", inference_controls={"thinking": "enabled"})
    row["binding"] = dict(row["binding"], model="test/reasoner:free")
    data["models"].append(row)
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps(data))
    catalog = ExecutionCatalog(tmp_path, base, path=path, free_only=True)
    profile, _ = catalog.select({"harness": harness, "model_id": "fixture-reasoner"})
    assert profile.budget.thinking == "enabled"
    assert profile.model.model.endswith(":free")
    for identity in ["or-thinkingmachines-inkling-free", "or-thinkingmachines-inkling-small-free"]:
        assert identity not in catalog.models
        with pytest.raises(ValueError):
            catalog.select({"harness": harness, "model_id": identity})


@pytest.mark.parametrize("expected", [12288, 4096])
def test_scientist_output_budget_uses_model_ceiling(tmp_path, expected):
    identity = "or-nvidia-nemotron-3-5-lightning-free"
    root = Path(__file__).resolve().parents[3]
    base = Profile.from_dict(json.loads((root / "configs/harness/free_science_goal.json").read_text()))
    data = json.loads((root / "configs/harness/free_execution_catalog.json").read_text())
    next(row for row in data["models"] if row["id"] == identity)["max_output_tokens"] = expected
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps(data))
    catalog = ExecutionCatalog(tmp_path, base, path=path, free_only=True)
    profile, _ = catalog.select({"harness": "expert-deepseek-harness", "model_id": identity})
    assert profile.budget.output_tokens == expected
    assert profile.budget.model_calls == base.budget.model_calls
    assert profile.budget.tool_calls == base.budget.tool_calls
