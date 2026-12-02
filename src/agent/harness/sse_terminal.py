"""Read bounded provider bodies through the first complete protocol terminal frame."""
from __future__ import annotations

import json

from .sse_frames import FrameDecoder, payload


class StreamTerminal:
    def __init__(self, protocol="chat"):
        self.protocol = protocol
        self.decoder = FrameDecoder()
        self.done = False

    def events(self, chunk):
        """Yield SSE data for preview, including the completed Responses object but no post-terminal data."""
        if self.done:
            return
        for frame in self.decoder.feed(chunk):
            data = payload(frame)
            if not data.strip():
                continue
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

    def feed(self, chunk):
        for _ in self.events(chunk):
            pass
        return self.done


async def read_provider_body(response, raw, *, protocol, preview, max_bytes=16_000_000):
    """Preserve received bytes for validation and accounting, including on failure."""
    parser = StreamTerminal(protocol) if protocol and preview is None else None
    async for chunk in response.aiter_bytes():
        raw.extend(chunk)
        if len(raw) > max_bytes:
            raise ValueError("Provider response exceeds byte budget")
        if preview is not None and await preview.feed(chunk):
            break
        if parser is not None and parser.feed(chunk):
            break
