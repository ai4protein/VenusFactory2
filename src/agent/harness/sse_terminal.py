"""Read bounded provider bodies through the first complete protocol terminal frame."""
from __future__ import annotations

import json


class StreamTerminal:
    def __init__(self, protocol="chat"):
        self.protocol = protocol
        self.pending = bytearray()
        self.data = []
        self.done = False

    def events(self, chunk):
        """Yield SSE data for preview, including the completed Responses object but no post-terminal data."""
        if self.done:
            return
        start = 0
        while (end := chunk.find(b"\n", start)) >= 0:
            line = chunk[start:end]
            start = end + 1
            if self.pending:
                self.pending.extend(line)
                line = bytes(self.pending)
                self.pending.clear()
            line = line.rstrip(b"\r")
            if line.startswith(b"data:"):
                self.data.append(line[5:].lstrip(b" "))
            elif not line and self.data:
                data = b"\n".join(self.data)
                self.data.clear()
                if data == b"[DONE]":
                    if self.protocol == "chat":
                        self.done = True
                        return
                    continue
                if self.protocol == "responses":
                    try:
                        event = json.loads(data)
                    except ValueError:
                        # Keep malformed bytes for the gateway's final validation.
                        event = None
                    self.done = isinstance(event, dict) and event.get("type") == "response.completed"
                yield data
                if self.done:
                    return
        self.pending.extend(chunk[start:])

    def feed(self, chunk):
        for _ in self.events(chunk):
            pass
        return self.done


async def read_provider_body(response, raw, *, protocol, preview):
    """Preserve received bytes for validation and accounting, including on failure."""
    parser = StreamTerminal(protocol) if protocol and preview is None else None
    async for chunk in response.aiter_bytes():
        raw.extend(chunk)
        if len(raw) > 16_000_000:
            raise ValueError("Provider response exceeds byte budget")
        if preview is not None and await preview.feed(chunk):
            break
        if parser is not None and parser.feed(chunk):
            break
