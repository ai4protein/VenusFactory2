"""The candidate and its test driver may see only the selected installation and fixture."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from scripts.harness.verify_candidate import offline_sandbox


@pytest.mark.skipif(sys.platform != "linux" or not shutil.which("bwrap"), reason="Requires Linux bubblewrap")
def test_candidate_and_test_driver_cannot_read_host_files(tmp_path):
    root = tmp_path / "installation"
    output = tmp_path / "evidence"
    output.mkdir()
    release = root / "runtime/local/harnesses/claude-code/versions/test"
    release.mkdir(parents=True)
    canaries = [root / ".env", root / "runtime/other-session", tmp_path / "operator-home/private"]
    for path in canaries:
        path.parent.mkdir(exist_ok=True)
        path.write_text("host-only")
    binary = release / "cli"
    binary.write_text("#!/bin/sh\nfor file in \"$@\"; do test ! -e \"$file\" || exit 21; done\n")
    binary.chmod(0o755)
    command, paths = offline_sandbox("claude-code", {"claude_bin": binary}, output)
    private = [*map(str, canaries), "/project/.env", "/project/runtime", str(Path.home())]
    driver = """import os, pathlib, subprocess, sys
binary, host_namespace, *private = sys.argv[1:]
assert os.readlink('/proc/self/ns/pid') != host_namespace
assert all(not pathlib.Path(path).exists() for path in private)
subprocess.run([binary, *private], check=True)
"""
    proc = subprocess.run(
        [*command, "/opt/venus-runtime/bin/python", "-I", "-c", driver, paths["claude_bin"],
         os.readlink("/proc/self/ns/pid"), *private],
        capture_output=True, text=True,
        env={"PATH": "/usr/bin:/bin", "HOME": "/tmp/private-home", "LANG": "C.UTF-8"},
    )
    if proc.returncode and proc.stderr.startswith("bwrap:") and "permission" in proc.stderr.lower():
        pytest.skip("User namespaces disabled by this host")
    assert proc.returncode == 0, proc.stderr
