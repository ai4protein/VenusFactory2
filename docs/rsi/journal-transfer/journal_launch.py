"""Local client boundary. Only a version query or the pinned one-turn CLI is admissible."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading

import journal_packet as bridge
from journal_packet import FIRST, NEXT, ROOT, study
from transport import digest, need, pack

LAUNCH = ROOT / "launch.json"
REPO = ROOT.parents[2]
BASE = REPO.parent
VERSION = ("--version",)
MODEL = "gpt-6.3-astra"
EFFORT = "ultra"
TURN = (
    "exec",
    "--model",
    MODEL,
    "-c",
    'model_reasoning_effort="ultra"',
    "--disable",
    "shell_tool",
    "--disable",
    "multi_agent",
    "--ephemeral",
    "--ignore-user-config",
    "--sandbox",
    "read-only",
    "--skip-git-repo-check",
    "--color",
    "never",
    "--json",
    "--output-schema",
    "schema.json",
    "-",
)
FIELDS = ("partition", "credit", "weight", "choose", "approve", "aim", "lever")
REQUIRED = tuple("journal_cohort.py journal_packet.py journal_launch.py journal_client.py".split())


def file(p):
    need(p.is_file() and not p.is_symlink() and p.resolve() == p.absolute())
    return p


def public(p):
    data = file(p).read_bytes()
    item = json.loads(data)
    need(data == pack(item))
    return item


def sources(meter):
    """Provider identification uses version output. This map identifies the Python client code."""
    paths = {
        Path(m.__file__).resolve()
        for m in tuple(sys.modules.values())
        if getattr(m, "__file__", None) and str(m.__file__).endswith(".py")
    }
    paths = {p for p in paths if p.is_relative_to(REPO)}
    paths.update([Path(meter.delivery.__file__).resolve(), study.PROMPT, study.FIFTH])
    need(all(ROOT / k in paths for k in REQUIRED))
    need(
        not any(
            name in sys.modules
            for name in (
                "journal_blind",
                "journal_source",
                "journal_author",
                "journal_teacher",
                "journal_screen",
            )
        )
    )
    return {p.relative_to(REPO).as_posix(): digest(file(p).read_bytes()) for p in paths}


def version_hash(executable):
    h = sha256()
    with executable.open("rb") as stream:
        for chunk in iter(lambda: stream.read(2**20), b""):
            h.update(chunk)
    return h.hexdigest()


def admit(condition):
    if not condition:
        raise PermissionError("journal client boundary")


def matches(args, expected):
    if isinstance(args, str):
        return args == subprocess.list2cmdline(expected)
    return type(args) in (list, tuple) and list(args) == list(expected)


class Boundary:
    """Defense in depth for the Python controller. Not an OS-level isolation guarantee."""

    def __init__(self, meter, phase=None):
        need(phase in (None, FIRST, NEXT))
        self.phase = phase
        self.exe = os.environ["CODEX_APP_RUNTIME_CLI_PATH"]
        self.env = {k: v for k, v in os.environ.items() if k.upper() in meter.delivery.ENV}
        self.temp = Path(tempfile.gettempdir()).resolve()
        self.folder = study.directory(phase) if phase else None
        self.approved = {study.PROMPT, study.FIFTH, LAUNCH}
        if phase:
            self.approved.update([bridge.packet(phase), ROOT / (phase + ".lock")])
        self.local = threading.local()
        self.can_send = False
        self.queries = 0
        self.turns = 0
        self.lock = threading.Lock()

    def process(self, exe, args, cwd, env):
        # On Windows CreateProcess may take its executable solely from the quoted first argument.
        admit(exe == self.exe or (sys.platform == "win32" and exe is None))
        admit(env == self.env and cwd and Path(cwd).resolve().parent == self.temp)
        if matches(args, [self.exe, *VERSION]):
            self.local.checked = cwd
            with self.lock:
                self.queries += 1
            return
        admit(self.can_send and self.phase and matches(args, [self.exe, *TURN]))
        admit(getattr(self.local, "checked", None) == cwd)
        schema = Path(cwd) / "schema.json"
        expected = dict(
            type="object",
            required=list(FIELDS),
            additionalProperties=False,
            properties={k: {"type": "string"} for k in FIELDS},
        )
        admit(json.loads(file(schema).read_bytes()) == expected)
        with self.lock:
            admit(self.turns < 3 * study.delivery.COHORTS[self.phase])
            self.turns += 1
        self.local.checked = None

    def access(self, p, write):
        if not p.is_relative_to(BASE):
            return
        if self.folder is not None and p.is_relative_to(self.folder):
            return
        if self.phase is None and p == LAUNCH:
            return
        admit(not write and (p in self.approved or (p.is_relative_to(REPO) and p.suffix == ".py")))

    def __call__(self, event, args):
        if event == "subprocess.Popen":
            return self.process(*args)
        if event in (
            "os.system",
            "os.exec",
            "os.posix_spawn",
            "socket.connect",
            "socket.getaddrinfo",
        ):
            raise PermissionError("no alternate transport")
        if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
            name, _, flags = args
            write = bool(
                (flags or 0) & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)
            )
            raw = Path(os.path.abspath(os.fsdecode(name)))
            self.access(raw, write)
            if raw.is_relative_to(BASE):
                self.access(raw.resolve(), write)


def probe(meter, guard):
    need(
        study.writers.FIELDS == FIELDS
        and meter.delivery.MODEL == MODEL
        and meter.delivery.EFFORT == EFFORT
    )
    need(study.delivery.LIMIT == 1200 and meter.delivery.LIMIT == 8000)
    need((study.delivery.RUNTIME, study.delivery.EFFORT) == (MODEL, EFFORT))
    binary = Path(guard.exe)
    need(binary.is_absolute() and binary.is_file())
    need(guard.turns == guard.queries == 0 and not guard.can_send)

    def once(_):
        with tempfile.TemporaryDirectory() as tmp:
            raw = subprocess.check_output(
                [guard.exe, *VERSION], cwd=tmp, env=guard.env, timeout=12, stderr=subprocess.DEVNULL
            ).strip()
            need(re.fullmatch(rb"codex-cli [a-zA-Z0-9_.+-]{1,64}", raw))
            return raw.decode("ascii")

    with ThreadPoolExecutor(max_workers=3) as pool:
        versions = list(pool.map(once, range(3)))
    need(len(set(versions)) == 1 and guard.queries == 3 and guard.turns == 0)
    return dict(
        cli=versions[0],
        binary_sha256=version_hash(binary),
        probes=3,
        turns=0,
        requested=MODEL,
        effort=EFFORT,
        exec_arguments=list(TURN),
        python=sys.version.split()[0],
        client=sources(meter),
    )
