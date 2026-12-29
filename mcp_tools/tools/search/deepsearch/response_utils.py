import json
from typing import Any, Dict

try:
    from mcp_tools.tools.database._responses import error_response as error_response
except ModuleNotFoundError as exc:
    if exc.name != "mcp_tools":
        raise
    # Direct file loaders do not always put the repository on sys.path.
    from pathlib import Path
    from runpy import run_path

    _responses = Path(__file__).resolve().parents[2] / "database" / "_responses.py"
    error_response = run_path(str(_responses))["error_response"]


def element_text(element):
    """Retain text before, inside and after inline XML formatting."""
    if element is None:
        return ""
    return " ".join("".join(element.itertext()).split())


def query_success_response(
    content: str,
    query_time_ms: int = 0,
    source: str = "unknown",
) -> str:
    """Build JSON for query success: status, content, execution_context."""
    out: Dict[str, Any] = {
        "status": "success",
        "content": content,
        "execution_context": {"query_time_ms": query_time_ms, "source": source},
    }
    return json.dumps(out, ensure_ascii=False)
