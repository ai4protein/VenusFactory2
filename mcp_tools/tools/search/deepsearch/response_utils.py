import json
from typing import Any, Dict

from mcp_tools.tools.database._responses import error_response as error_response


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
