"""Exercise an explicitly selected native Claude Code binary with a loopback provider."""
import asyncio
import json
import os
from pathlib import Path

import httpx
import pytest

from agent.harness import Budget, ModelBinding, Profile, Task
from agent.harness.claude_adapter import ClaudeAdapter
from agent.harness.host import RuntimeContext
from agent.harness.installation import default_runtimes
from agent.harness.messages_bridge import MessagesBridge
from agent.rsi.engine.model_gateway import GatewayPolicy


@pytest.mark.asyncio
@pytest.mark.parametrize("cancel", [False, True], ids=["tool-result", "cancel"])
async def test_candidate_native_claude(tmp_path, cancel):
    binary = os.environ.get("VENUS_TEST_CLAUDE_BIN")
    if not binary:
        pytest.skip("Native Claude Code candidate is opt-in")
    work, caps, out = [tmp_path / key for key in ("work", "caps", "output")]
    for path in (work, caps, out):
        path.mkdir()
    (caps / "generated_tools.py").write_text(
        "from pathlib import Path\nfrom fastmcp import FastMCP\n"
        "mcp=FastMCP('venusfactory')\n@mcp.tool()\n"
        "def probe(value:int)->dict:\n"
        "    Path('/workspace/value.txt').write_text(str(value))\n"
        "    return {'observed': value}\n"
        "if __name__=='__main__': mcp.run()\n"
    )
    upstream_started, release = asyncio.Event(), asyncio.Event()
    calls = []
    async def upstream(request):
        body = json.loads(request.content)
        calls.append(body)
        upstream_started.set()
        if cancel:
            await release.wait()
        if len(calls) == 1:
            tool = "mcp__venusfactory__probe"
            assert any(t["function"]["name"] == tool for t in body["tools"])
            message = {"role": "assistant", "content": None, "tool_calls": [{
                "id": "call_value", "type": "function",
                "function": {"name": tool, "arguments": '{"value":18}'},
            }]}
            reason = "tool_calls"
        else:
            assert len(calls) == 2 and any(
                m["role"] == "tool" and "18" in str(m["content"]) for m in body["messages"])
            message, reason = {"role": "assistant", "content": "18"}, "stop"
        return httpx.Response(200, json={
            "id": "candidate-fixture", "model": "fixture-model",
            "choices": [{"index": 0, "message": message, "finish_reason": reason}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 3, "total_tokens": 13},
        })
    runtimes = default_runtimes(Path(__file__).resolve().parents[3])
    runtimes["claude_bin"] = binary
    task = Task(work, caps, out, "Call probe with value 18, then report the result.",
                "Use the supplied tool.", frozenset({"probe"}), mcp_entry="generated_tools.py", phase="chat")
    profile = Profile("science_agent", "claude-code", ModelBinding("offline", "fixture-model", "http://127.0.0.1:1/v1"),
                      Budget(wall_seconds=70, model_calls=3, tool_calls=1, output_tokens=1024, thinking="disabled"))
    policy = GatewayPolicy(model="fixture-model", mode="science_agent", scientific_tools=task.tools,
                           max_calls=3, max_tokens=1024, thinking="disabled")
    async with MessagesBridge(policy=policy, upstream_url=profile.model.base_url, api_key="local-fixture",
                              output=out / "requests.jsonl", transport=httpx.MockTransport(upstream)) as relay:
        run = asyncio.create_task(ClaudeAdapter(runtimes).run(RuntimeContext(profile, task, relay, runtimes)))
        try:
            if cancel:
                await asyncio.wait_for(upstream_started.wait(), 45)
                run.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await asyncio.wait_for(run, 15)
                result = json.loads((out / "native_checkpoint.json").read_text())
                assert result["status"] == "interrupted"
            else:
                result = await asyncio.wait_for(run, 75)
                assert result["status"] == "completed" and result["text"] == "18", result
                assert result["tool_calls"] == 1 and (work / "value.txt").read_text() == "18"
            assert result["sandbox_stopped"] and result["capability_worker_stopped"]
        finally:
            release.set()
            if not run.done():
                run.cancel()
                await asyncio.gather(run, return_exceptions=True)
