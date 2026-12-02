"""Frame provider SSE bytes before parsing or modifying JSON payloads."""
from __future__ import annotations

import json
import re

_LINE_END = re.compile(rb"\r\n|[\r\n]")


class FrameDecoder:
    """Keep partial lines across network chunks, including a split CRLF."""

    def __init__(self):
        self.pending = bytearray()
        self.lines = []
        self.after_cr = False

    def feed(self, chunk):
        if not chunk:
            return
        start = int(self.after_cr and chunk.startswith(b"\n"))
        self.after_cr = chunk.endswith(b"\r")
        for match in _LINE_END.finditer(chunk, start):
            line = chunk[start:match.start()]
            start = match.end()
            if self.pending:
                self.pending.extend(line)
                line = bytes(self.pending)
                self.pending.clear()
            if line:
                self.lines.append(line)
            else:
                frame, self.lines = self.lines, []
                yield frame
        self.pending.extend(chunk[start:])

    def finish(self):
        """Older Chat endpoints sometimes omit the final blank line at EOF."""
        if self.pending:
            self.lines.append(bytes(self.pending))
            self.pending.clear()
        if self.lines:
            frame, self.lines = self.lines, []
            yield frame


def frames(raw, *, require_terminated=False):
    decoder = FrameDecoder()
    yield from decoder.feed(raw)
    if require_terminated and (decoder.pending or decoder.lines):
        raise ValueError("Unterminated provider SSE event")
    yield from decoder.finish()


def data_field(line):
    return line == b"data" or line.startswith(b"data:")


def payload(frame):
    return b"\n".join(line[5:].removeprefix(b" ") for line in frame if data_field(line))


def data_events(raw):
    return (payload(frame) for frame in frames(raw))


class ChatEvents:
    """Writable Chat JSON events plus the original ordered SSE metadata fields."""

    def __init__(self, raw):
        self.frames = list(frames(raw))
        self.objects = {}
        for index, frame in enumerate(self.frames):
            data = payload(frame).strip()
            if data and data != b"[DONE]":
                self.objects[index] = json.loads(data)

    def encode(self):
        lines = []
        for index, frame in enumerate(self.frames):
            if index in self.objects:
                serialized = b"data: " + json.dumps(self.objects[index], ensure_ascii=False).encode()
                for line in frame:
                    if data_field(line):
                        if serialized is not None:
                            lines.append(serialized)
                            serialized = None
                    else:
                        lines.append(line)
            else:
                lines.extend(frame)
            lines.append(b"")
        return b"\n".join(lines) + b"\n"
