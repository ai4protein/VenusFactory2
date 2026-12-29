"""Single-writer, whole-batch recovery for the offline reviewer experiment.

Pass adapter and meter under one outer provenance.annotate context. Only
adapter.wave may dispatch. A start record without a matching commit is
terminal, even when no delivery has yet left a visible receipt.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import re


_BATCHES = 32
_MODEL = "gpt-6.3-astra"
_EFFORT = "ultra"
_TOKENS = ("input_tokens", "output_tokens", "total_tokens", "cached_input_tokens",
           "reasoning_output_tokens")
_FATAL = {"desktop_unavailable", "model_unavailable", "model_mismatch", "effort_mismatch",
          "unexpected_tool", "invalid_usage", "transport_exception", "invalid_cli_version"}


def _need(ok):
    if not ok:
        raise ValueError("Invalid or incomplete batch history")


def _wire(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def _hash(raw):
    return sha256(raw).hexdigest()


def _plain(path):
    _need(not path.is_symlink() and path.resolve() == path.absolute())


def _read(path):
    _plain(path)
    _need(path.is_file())
    return path.read_bytes()


def _create(path, value):
    data = _wire(value)
    with path.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    if os.name == "posix":
        fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    return _hash(data)


def _lock(stream):
    # OS locks are released when the descriptor closes, including on exit.
    if os.name == "nt":
        import msvcrt
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def _lines(path, count):
    if count == 0:
        _need(not path.exists() and not path.is_symlink())
        return []
    raw = _read(path)
    rows = [json.loads(line) for line in raw.splitlines()]
    _need(len(rows) == count and b"".join(map(_wire, rows)) == raw)
    return rows


def _describe(job):
    name, text, fields, parser = job
    _need(type(name) is str and re.fullmatch(r"[a-z0-9-]{1,64}", name))
    _need(type(text) is str and text.strip() and callable(parser))
    _need(type(fields) is tuple and fields and all(type(k) is str and k.strip() for k in fields))
    _need(len(set(fields)) == len(fields))
    return dict(case=name, request=_hash(text.encode()), fields=_hash(_wire(fields)))


def _verify_job(job, row, raw, meter):
    """Replay the private delivery through validation, never invocation."""
    name, text, fields, parser = job
    _need(_hash(raw) == row["receipt_digest"])
    data = json.loads(raw)
    meter.verify(data)
    _need(data["id"] == name == row["case"] and data["prompt"] == text)
    _need(data["prompt_sha256"] == row["request"] == _hash(text.encode()))
    _need(data["requested"] == row["requested"] == _MODEL and data["timeout_limit"] == 720)
    _need(data["effort"] == row["effort"] == _EFFORT)
    _need(data["actual_model"] in (None, _MODEL) and data.get("observed_effort") in (None, _EFFORT))
    _need(row["observed_model"] is (data["actual_model"] is not None))
    _need(row["observed_effort"] is (data.get("observed_effort") is not None))
    for k in ("version", "seconds", "reconnections", "cost_usd"):
        _need(data.get(k) == row[k])
    issues = set(data["problems"])
    if data["error"] is not None:
        issues.add(data["error"])
    _need(row["issues"] == sorted(issues) and not issues.intersection(_FATAL))
    usage = {k: data[k] for k in _TOKENS}
    _need(_wire(usage) == _wire(row["usage"]))
    _need(all(v is None or type(v) is int and v >= 0 for v in usage.values()))
    source = "reported" if data.get("explicit_total") else "summed"
    _need(row["total_source"] == ("unknown" if usage["total_tokens"] is None else source))
    rule = None
    if issues:
        status = "failed_delivery"
    else:
        _need(_hash(data["raw"].encode()) == data["answer_sha256"])
        obj = json.loads(data["raw"])
        _need(type(obj) is dict and set(obj) == set(fields))
        _need(all(type(v) is str and v.strip() for v in obj.values()))
        try:
            rule = parser(obj)
        except (ValueError, TypeError, KeyError, RecursionError):
            status = "invalid_expression"
        else:
            _need(rule is not None)
            status = "valid"
    _need(row["status"] == status and _wire(row["rule"]) == _wire(rule))
    return all(usage[k] is not None for k in _TOKENS[:3])


class Session:
    """Replay the original job sequence from zero on every entry."""

    def __init__(self, root: Path, method: str):
        _need(type(method) is str and re.fullmatch("[0-9a-f]{64}", method))
        self.root = Path(root).absolute()
        self.state = self.root / ".batches"
        self.private = self.root / "private"
        self.requests = self.root / "requests.jsonl"
        self.attempts = self.root / "attempts.jsonl"
        self.header = dict(method=method, model=_MODEL, effort=_EFFORT, timeout=720,
                           batches=_BATCHES, size=3, format=1)
        self._file = None
        self._ready = False

    def __enter__(self):
        _need(self._file is None)
        _plain(self.root)
        new = not self.root.exists()
        if new:
            self.root.mkdir()
            self.state.mkdir()
            self.private.mkdir()
            _create(self.state / "owner", 1)
        for directory in (self.root, self.state, self.private):
            _plain(directory)
            _need(directory.is_dir())
        lock = self.state / "owner"
        _plain(lock)
        self._file = lock.open("r+b")
        try:
            _lock(self._file)
            _need(self._file.read() == _wire(1))
            if new:
                _create(self.state / "reservation", self.header)
            self._count = len(list(self.state.glob("*.done")))
            _need(self._count <= _BATCHES)
            self._head, self._names, self._saved = self._inspect()
            self._index = 0
            self._metered = self._ready = True
            return self
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def __exit__(self, *_):
        self._ready = False
        if self._file is not None:
            self._file.close()
            self._file = None

    def _inspect(self, tail=None):
        """Bind the entire committed prefix and, optionally, one new batch."""
        _need(not (self.root / "halted.json").exists())
        for directory in (self.state, self.private):
            _plain(directory)
        header = _read(self.state / "reservation")
        _need(header == _wire(self.header))
        previous = _hash(header)
        size = self._count + int(tail is not None)
        expected = {"owner", "reservation"}
        expected.update(f"{i:02}.start" for i in range(size))
        expected.update(f"{i:02}.done" for i in range(self._count))
        _need({p.name for p in self.state.iterdir()} == expected)
        requests = _lines(self.requests, 3*size)
        events = _lines(self.attempts, 6*size)
        names, saved = set(), []
        for i in range(size):
            start = _read(self.state / f"{i:02}.start")
            batch = json.loads(start)["jobs"]
            _need(len(batch) == 3 and start == _wire(dict(batch=i, previous=previous, jobs=batch)))
            if i == self._count:
                _need(start == _wire(tail))
            rows = requests[3*i:3*i+3]
            audit = events[6*i:6*i+6]
            for k, (job, row) in enumerate(zip(batch, rows, strict=True)):
                begin, end = audit[k], audit[k+3]
                name = job["case"]
                _need(re.fullmatch(r"[a-z0-9-]{1,64}", name) and name not in names)
                names.add(name)
                _need(name == begin["name"] == end["name"] == row["case"])
                _need(job["request"] == begin["prompt_digest"] == row["request"])
                _need(begin["event"] == "reserved" and end["event"] == row["status"])
                _need(end["digest"] == _hash(_wire(row)))
                _need(_hash(_read(self.private / (name + ".json"))) == row["receipt_digest"])
                _need(not _FATAL.intersection(row["issues"]))
            seal = dict(start=_hash(start), requests=_hash(_wire(rows)), attempts=_hash(_wire(audit)))
            if i < self._count:
                _need(_read(self.state / f"{i:02}.done") == _wire(seal))
            previous = _hash(_wire(seal))
            saved.append((batch, rows, seal))
        _need({p.name for p in self.private.iterdir()} == {v + ".json" for v in names})
        return previous, names, saved

    def send(self, adapter, meter, jobs):
        _need(self._ready and self._index < _BATCHES)
        self._ready = False  # No further dispatch on this handle after any exception.
        jobs = tuple(jobs)
        _need(len(jobs) == 3)
        description = list(map(_describe, jobs))
        i = self._index
        fresh = i == self._count
        if fresh:
            names = {j["case"] for j in description}
            _need(len(names) == 3 and names.isdisjoint(self._names))
            _need(self._inspect()[0] == self._head)
            start = dict(batch=i, previous=self._head, jobs=description)
            _create(self.state / f"{i:02}.start", start)
            events = adapter.wave(meter, jobs, self.requests)
            head, new_names, saved = self._inspect(start)
            _, rows, seal = saved[i]
            _need(_wire(events) == _wire(rows))
        else:
            original, rows, _ = self._saved[i]
            _need(original == description)
        for job, row in zip(jobs, rows, strict=True):
            raw = _read(self.private / (row["case"] + ".json"))
            if not _verify_job(job, row, raw, meter):
                self._metered = False
        if fresh:
            for path in (self.requests, self.attempts):
                with path.open("r+b") as stream:
                    os.fsync(stream.fileno())
            _create(self.state / f"{i:02}.done", seal)
            self._head, self._names = head, new_names
            self._count += 1
        self._index += 1
        self._ready = True
        return rows

    def finish(self):
        """Mark all 96 slots accounted for. Scientific eligibility is separate."""
        _need(self._ready and self._index == self._count == _BATCHES)
        self._ready = False
        _need(self._metered and self._inspect()[0] == self._head)
        return _create(self.state / "complete", dict(last=self._head, method=self.header["method"]))
