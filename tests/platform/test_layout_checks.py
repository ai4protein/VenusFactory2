"""Protect source boundaries and references shipped in the application registry."""

import ast
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("layout_check", ROOT / "scripts/check_layout.py")
checks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checks)


def test_legacy_entry_check_uses_exact_case(tmp_path):
    (tmp_path / "scripts").mkdir()
    assert checks.exact_entry(tmp_path / "scripts")
    assert not checks.exact_entry(tmp_path / "Scripts")
    assert not checks.exact_entry(tmp_path / "missing" / "tools")
    other = tmp_path / "legacy"
    (other / "Scripts").mkdir(parents=True)
    assert checks.exact_entry(other / "Scripts")


@pytest.mark.parametrize("source", [
    "events", "session_boundary", "web_native_worker", "dsh_worker", "installation",
    "adapters", "kimi_adapter", "kimi_web_client", "kimi_web_events", "kimi_web_sandbox",
])
@pytest.mark.parametrize("statement", [
    "from .web_worker import emit",
    "from agent.harness.web_worker import _mcp_input_schema",
    "import agent.harness.web_native_worker as native",
    "from . import web_native_worker",
    "from ..harness import web_worker",
    "from src.agent.harness.web_worker import emit",
    "def run():\n    from .web_worker import emit",
])
def test_shared_contracts_and_adapters_reject_entry_point_imports(source, statement):
    path = ROOT / f"src/agent/harness/{source}.py"
    assert checks.harness_worker_import_errors(path, ast.parse(statement), ROOT)


@pytest.mark.parametrize("source,statement", [
    ("web_worker", "from agent.harness.web_native_worker import run"),
    ("autonomous_research", "from .web_native_worker import run"),
    ("session_boundary", "from .events import emit"),
    ("events", "from .request_recovery import audit_recovery"),
    ("web_native_worker", "from .session_boundary import prepare_tool_arguments"),
    ("dsh_worker", "import library.worker"),
    ("kimi_adapter", "from .kimi_web_sandbox import KimiWebSandbox"),
    ("kimi_web_client", "from .kimi_web_events import KimiTranscript"),
    ("kimi_web_events", "from agent.kimi_client import KimiEvent"),
    ("kimi_web_sandbox", "from .prepared_mcp import PreparedMcp"),
    ("installation", "from agent.rsi.engine.model_policy import read_model_configuration"),
    ("adapters", "from .kimi_adapter import KimiAdapter"),
])
def test_dispatch_and_shared_contract_imports_remain_valid(source, statement):
    path = ROOT / f"src/agent/harness/{source}.py"
    assert not checks.harness_worker_import_errors(path, ast.parse(statement), ROOT)


def write_dataset_registry(root, reference):
    (root / "src").mkdir()
    (root / "src/constant.json").write_text(json.dumps({"dataset_configs": {"Example": reference}}))


@pytest.mark.parametrize("reference", ["data/missing.json", "data/config", "../outside.json", ""])
def test_dataset_registry_rejects_unusable_config_paths(tmp_path, reference):
    write_dataset_registry(tmp_path, reference)
    errors = checks.dataset_config_errors(tmp_path)
    assert len(errors) == 1
    assert "dataset_configs.Example" in errors[0]


@pytest.mark.parametrize("content", ["not json", "[]", "null"])
def test_dataset_registry_rejects_invalid_config_documents(tmp_path, content):
    write_dataset_registry(tmp_path, "data/preset.json")
    (tmp_path / "data").mkdir()
    (tmp_path / "data/preset.json").write_text(content)
    assert checks.dataset_config_errors(tmp_path)


def test_dataset_registry_accepts_nested_shipped_config(tmp_path):
    write_dataset_registry(tmp_path, "data/example/preset.json")
    (tmp_path / "data/example").mkdir(parents=True)
    (tmp_path / "data/example/preset.json").write_text('{"dataset": "public/example"}')
    assert checks.dataset_config_errors(tmp_path) == []


def test_shipped_dataset_registry_has_no_broken_references():
    assert checks.dataset_config_errors(ROOT) == []


def test_component_tests_stay_out_of_runtime_packages_and_the_test_root(tmp_path):
    for name in ('backend/test_api.py', 'mcp_tools/protocol_test.py', 'tests/test_mixed.py',
                 'tests/web/test_api.py', 'tests/conftest.py', 'src/agent/vendor/sample/test_api.py'):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    assert [Path(message.split(":", 1)[0]).as_posix() for message in checks.misplaced_tests(tmp_path)] == [
        'backend/test_api.py', 'mcp_tools/protocol_test.py', 'tests/test_mixed.py',
    ]
