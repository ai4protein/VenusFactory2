"""Scientist stage hints must match enabled, discoverable tools and review policy."""

from types import SimpleNamespace

import pytest

from agent.harness.capability_review import validate_spec
from agent.harness.research_focus import admitted_tools, selected_tools
from agent.harness.research_workspace import RESEARCH_TOOLS, ResearchWorkspace
from agent.harness.tool_disclosure import ToolDisclosure
from mcp_tools.tools.tool_surface import WORKSPACE_PRIMITIVES


CHECKPOINT = "submit_research_checkpoint"
REQUIREMENTS = "get_research_review_requirements"
PROPOSE = "propose_research_capability"


def tools(exclude=()):
    return [SimpleNamespace(name=name, description=name)
            for name in (*RESEARCH_TOOLS, *WORKSPACE_PRIMITIVES) if name not in exclude]


@pytest.mark.parametrize(("kind", "verification", "expected"), [
    ("tool", "execution", [REQUIREMENTS, "write_session_file", "run_session_python"]),
    ("tool", "review", [REQUIREMENTS, PROPOSE, CHECKPOINT]),
    ("tool", "delivery", [REQUIREMENTS, PROPOSE, CHECKPOINT]),
    ("analysis", "execution", ["read_session_file", "run_session_python", CHECKPOINT]),
    ("report", "artifact", ["read_session_file", "write_session_file", CHECKPOINT]),
])
def test_pending_step_selects_only_available_tools(kind, verification, expected):
    plan = {"deliverable": kind, "steps": [
        {"verification": "artifact", "status": "completed"},
        {"verification": verification, "status": "pending"},
    ]}
    context = {"plan": plan, "model_development": {"next_action": {"stage": "evaluate_baseline"}}}
    assert selected_tools(context, tools()) == expected
    assert selected_tools(context, tools(exclude=expected[:1])) == expected[1:]
    mapping = {t.name: t for t in tools(exclude=expected[:1])}
    focus = admitted_tools({"research_focus": expected}, mapping)
    assert focus == set(expected[1:])
    if kind in {"analysis", "report"}:
        assert set(expected) <= WORKSPACE_PRIMITIVES | {CHECKPOINT}
    del mapping[CHECKPOINT]
    assert not admitted_tools({"research_focus": expected}, mapping)


@pytest.mark.parametrize("stage", ["submit_for_review", "revise_submission"])
def test_review_does_not_redirect_to_training(stage):
    context = {"plan": {"deliverable": "model"}, "model_development": {"next_action": {"stage": stage}}}
    assert selected_tools(context, tools()) == [REQUIREMENTS, PROPOSE, CHECKPOINT]


def test_focus_does_not_authorize_new_operations():
    with pytest.raises(ValueError, match="Invalid research tool focus"):
        admitted_tools({"research_focus": ["run_session_shell"]}, {CHECKPOINT: object()})
    with pytest.raises(ValueError, match="Invalid research tool focus"):
        admitted_tools({"research_focus": list(WORKSPACE_PRIMITIVES)}, {CHECKPOINT: object()})


def test_discovery_separates_review_from_training_and_respects_denials(tmp_path):
    service = ResearchWorkspace(tmp_path / "work", tmp_path / "ctl", {"steps": [], "deliverable": "tool"})
    mapping = {t.name: t for t in service.tools()}
    assert mapping[CHECKPOINT].metadata["discovery_category"] == "delivery"
    disclosure = ToolDisclosure(mapping, schema=lambda _: {}, allowed=lambda t: t.name != PROPOSE,
                                direct=WORKSPACE_PRIMITIVES | {CHECKPOINT})
    assert {row["id"] for row in disclosure.overview()["categories"]} == {"review", "training"}
    review = disclosure.search({"category": "review"})
    assert [t["name"] for t in review["tools"]] == [REQUIREMENTS]
    training = disclosure.search({"category": "training"})
    assert "train_research_model" in {t["name"] for t in training["tools"]}
    assert not {PROPOSE, REQUIREMENTS, CHECKPOINT}.intersection(t["name"] for t in training["tools"])


@pytest.mark.asyncio
async def test_review_template_matches_actual_deliverable(tmp_path):
    service = ResearchWorkspace(tmp_path / "work", tmp_path / "ctl", {"steps": [], "deliverable": "tool"})
    guide = await service.get_research_review_requirements()
    spec = validate_spec(guide["review_spec"])
    assert spec["kind"] == "tool" and "run(inputs)" in guide["tool_rules"]
    assert not {"fitted_files", "evaluation_file", "development_experiment_id"}.intersection(spec)
    assert not {"model_rules", "evaluation_preflight", "evaluation_file_format"}.intersection(guide)
    service.plan["deliverable"] = "model"
    model = await service.get_research_review_requirements()
    assert validate_spec(model["review_spec"])["kind"] == "model"
    assert "model_rules" in model and "tool_rules" not in model
