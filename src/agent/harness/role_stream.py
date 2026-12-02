"""Collect a bounded text-only scientific role from the common streaming protocol."""
from __future__ import annotations

import json

from .sse_frames import data_events
from .sse_terminal import read_provider_body


async def read_role_stream(response):
    raw = bytearray()
    await read_provider_body(response, raw, protocol="chat", preview=None, max_bytes=2_000_000)
    text, model, finish, done = [], None, None, False
    for payload in data_events(raw):
        payload = payload.strip()
        if payload == b"[DONE]":
            done = True
            break
        if not payload:
            continue
        item = json.loads(payload)
        if not isinstance(item, dict) or item.get("error"):
            raise ValueError("Scientific role stream returned an error")
        model = item.get("model", model)
        for choice in item.get("choices", []):
            if choice.get("index", 0) != 0:
                raise ValueError("Scientific role returned multiple choices")
            delta = choice.get("delta") or {}
            if delta.get("tool_calls") or delta.get("function_call"):
                raise ValueError("Scientific roles may return complete text only")
            if delta.get("role", "assistant") != "assistant":
                raise ValueError("Invalid scientific role response")
            content = delta.get("content")
            if content is not None:
                if not isinstance(content, str):
                    raise ValueError("Scientific role response is not text")
                text.append(content)
            if choice.get("finish_reason"):
                finish = choice["finish_reason"]
    if not done or not finish:
        raise ValueError("Scientific role stream ended without completion")
    return {"model": model, "choices": [{"finish_reason": finish,
            "message": {"role": "assistant", "content": "".join(text)}}]}
