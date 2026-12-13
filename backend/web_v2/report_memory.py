"""Session-scoped journal for the local Scientist report editor."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import stat
from contextlib import contextmanager
from dataclasses import astuple
from pathlib import Path

from .report_lessons import LessonBook, decode, measure, scan_count
from .report_proof import compose

FILE = ".scientist-report-v1.jsonl"
LIMIT = 4 * 1024 * 1024
log = logging.getLogger(__name__)


def _hash(data):
    return hashlib.sha256(data).hexdigest()


def _encode(record):
    return json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"


@contextmanager
def _locked(path, *, create=False):
    import fcntl

    path = Path(path)
    if path.parent.is_symlink():
        raise ValueError("Unexpected report journal directory")
    flags = os.O_RDWR | os.O_APPEND | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(path, flags | (os.O_CREAT if create else 0), 0o600), "r+b") as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise ValueError("Expected a private report journal")
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        raw = handle.read(LIMIT + 1)
        if len(raw) > LIMIT:
            raise ValueError("Report journal exceeds the replay bound")
        yield handle, raw


def replay(raw, book=None, previous=None):
    if book is None:
        book = LessonBook()
    for line in raw.splitlines(keepends=True):
        obj = json.loads(line)
        if _encode(obj) != line or not isinstance(obj, dict):
            raise ValueError("Malformed report record")
        checksum = obj.pop("digest", None)
        if _hash(_encode(obj)) != checksum or obj.pop("parent", False) != previous:
            raise ValueError("Broken report history")
        previous = checksum
        if obj.pop("protocol", None) != "report-proof.v1":
            raise ValueError("Unknown report protocol")
        if set(obj) == {"restore"}:
            book.restore(obj["restore"])
        else:
            if set(obj) != {"task", "fields", "cost", "version"} or not re.fullmatch("[0-9a-f]{64}", obj["task"]):
                raise ValueError("Unknown report event")
            if len(book.seen) >= 1024:
                raise ValueError("Report task limit reached")
            parts = list(decode(obj["fields"]))
            revisions, scans = measure(book.rules, parts)
            cost = {"drafts": 1 + revisions, "preflights": scans, "scans": scan_count(book.rules, parts)}
            if obj["version"] != book.version or obj["cost"] != cost:
                raise ValueError("Inconsistent report replay")
            book.observe(obj["task"], parts)
    return book, previous


def _append(handle, raw, book, previous, data):
    obj = dict(data, parent=previous, protocol="report-proof.v1")
    record = _encode(dict(obj, digest=_hash(_encode(obj))))
    if len(raw) + len(record) > LIMIT - (0 if "restore" in data else 16384):
        raise ValueError("Report history is full")
    book, _ = replay(record, book, previous)
    handle.write(record)
    handle.flush()
    os.fsync(handle.fileno())
    return book


def review(path, restore=None):
    """Only explicit restores append records. Earlier snapshots remain available."""
    with _locked(path) as (handle, raw):
        book, previous = replay(raw)
        if restore is not None:
            book = _append(handle, raw, book, previous, {"restore": restore})
        return book.summary()


def local_editor(folder, goal, status, live):
    if live or status not in {
        "completed",
        "cancelled",
        "failed",
        "budget_exhausted",
    }:
        return None
    if os.environ.get("VENUS_SCIENTIST_REPORT_LEARNING", "1") != "1":
        return None
    folder = Path(folder)
    if folder.name != goal or folder.is_symlink():
        return None
    return ReportSession(folder.parent, goal)


class ReportSession:
    """Hold no file locks during a potentially lengthy ZIP export."""

    def __init__(self, folder, goal):
        if not re.fullmatch("[0-9a-f]{32}", goal):
            raise ValueError("Invalid report task ID")
        self.path = Path(folder) / FILE
        self.key = _hash(goal.encode())
        self.event = None
        self.outcome = "unrecorded"
        self.version = 0
        self.cost = None

    def draft(self, render):
        self.event = None
        try:
            with _locked(self.path, create=True) as (_, raw):
                self.snapshot = _hash(raw)
            book, self.parent = replay(raw)
            self.book = book
        except (OSError, ValueError, TypeError, RecursionError):
            self.outcome = "unavailable"
            log.warning("Report history unavailable. Using mandatory proof only.")
            return compose(render)[0]
        self.version = book.version
        text, parts, self.cost = compose(render, book.rules)
        if self.key in book.seen:
            self.outcome = "duplicate"
        elif len(parts) > 1024:
            self.outcome = "oversize"
        else:
            self.event = {
                "task": self.key,
                "version": self.version,
                "fields": [astuple(p) for p in parts],
                "cost": self.cost,
            }
        return text

    def commit(self):
        if self.event is None:
            return
        try:
            with _locked(self.path) as (handle, raw):
                if _hash(raw) != self.snapshot:
                    self.outcome = "stale"
                    return
                _append(handle, raw, self.book, self.parent, self.event)
                self.outcome = "saved"
        except (OSError, ValueError, TypeError, RecursionError):
            self.outcome = "unavailable"
            log.warning("Report delivered without updating the local history.")
        finally:
            self.event = None
