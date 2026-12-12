"""Verify the shared batch stream with stub predictors and no external services."""

import asyncio
import json

import pytest
from fastapi import HTTPException

from backend.web_v2 import advanced_tools_api as api
from backend.compute import admission


async def collect(route, request):
    response = await route(request)
    assert response.media_type == "text/event-stream"
    frames = []
    async for frame in response.body_iterator:
        event, data = frame.strip().splitlines()
        frames.append((event.removeprefix("event: "), json.loads(data.removeprefix("data: "))))
    return frames


@pytest.mark.parametrize("tool", ["protein-function", "functional-residue"])
@pytest.mark.parametrize("all_failed", [False, True])
def test_batch_stream_preserves_rows_and_reports_failures(monkeypatch, tool, all_failed):
    is_function = tool == "protein-function"
    request_type = api.ProteinFunctionBody if is_function else api.FunctionalResidueBody
    fields = {"datasets": ["fixture"]} if is_function else {}
    request = request_type(file_path="input.fasta", enable_ai=True, **fields)
    calls, summaries = [], []

    async def predict(item):
        calls.append(item)
        if all_failed or len(calls) == 2:
            raise HTTPException(400, "invalid row")
        return {"table": [{"score": 0.5}]}

    async def summarize(body):
        summaries.append(body)
        return {"summary": "summary"}

    operation = "run_" + tool.replace("-", "_")
    monkeypatch.setattr(admission, "online", lambda: False)
    monkeypatch.setattr(api, operation, predict)
    monkeypatch.setattr(api, "advanced_ai_summary", summarize)
    monkeypatch.setattr(api, "_ensure_fasta_path", lambda path, sequence: path)
    monkeypatch.setattr(api, "_load_normalized_fasta_from_path", lambda path: ">first\nX\n>second\nY\n")
    events = collect(getattr(api, operation + "_stream"), request)
    frames = asyncio.run(events)
    assert request.file_path == "input.fasta" and request.enable_ai
    assert [item.sequence for item in calls] == [">first\nX\n", ">second\nY\n"]
    assert all(type(item) is request_type and item.file_path is None and not item.enable_ai for item in calls)
    if is_function:
        assert all(item.datasets == ["fixture"] for item in calls)
    assert frames[0][0] == "progress"
    assert [kind for kind, _ in frames].count("done") == 1
    kind, final = frames[-1]
    assert kind == "done"
    if all_failed:
        assert not final["success"] and not summaries
        assert frames[-2] == ("error", {"message": "[1] first: invalid row", "status_code": 400})
    else:
        assert final["success"]
        assert [item.tool for item in summaries] == [tool]
        payload = final["result_payload"]
        assert payload["table"] == [{"sequence_index": 1, "Protein Name": "first", "score": 0.5}]
        assert payload["warnings"] == ["[2] second: invalid row"]
        assert payload["ai_summary"] == "summary"
