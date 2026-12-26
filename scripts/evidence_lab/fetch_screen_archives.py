"""Verify or restore the pinned SYNERGY+ raw files outside the source checkout.

Reads only the release and per-file SHA-256 values from the study manifest.
No third-party package, extraction or execution of downloaded content is required.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "docs/rsi/screening-study/corpus.json"
RELEASE = "d6c46f32bd0e325a64eafa9da6dd3bdb9db5579f"
ORIGIN = f"https://raw.githubusercontent.com/asreview/synergy-dataset/{RELEASE}/"
# SHA-256 of the sorted, compact JSON object {review/filename: file_sha256}.
FILE_MAP_SHA256 = "60ba6769f03ecdc37b2fda4fe7b3dd7a55d661dfb6ce92557880901ab05173aa"
TOTAL_BYTES = 1_495_180_702
MAX_FILE = 100 * 1024 * 1024


def inventory():
    data = json.loads(MANIFEST.read_bytes())
    if data["release"] != RELEASE:
        raise ValueError("Unexpected SYNERGY+ release")
    files = {
        f"{review}/{name}": digest
        for review, item in data["reviews"].items()
        for name, digest in item["sha256"].items()
    }
    canonical = json.dumps(files, sort_keys=True, separators=(",", ":")).encode()
    if hashlib.sha256(canonical).hexdigest() != FILE_MAP_SHA256:
        raise ValueError("Unexpected file names or checksums in corpus.json")
    return files


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def download(destination, name, expected):
    """Stage one bounded download, then publish only a matching file without replacing another."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    request = Request(ORIGIN + name, headers={"User-Agent": "VenusFactory2-ScreeningArchive/1"})
    for attempt in range(3):
        try:
            with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
                stage = Path(tmp) / "download"
                with urlopen(request, timeout=60) as response, stage.open("xb") as stream:
                    while block := response.read(1024 * 1024):
                        if stream.tell() + len(block) > MAX_FILE:
                            raise ValueError(f"Unexpected size of {name}")
                        stream.write(block)
                if digest(stage) != expected:
                    raise ValueError(f"SHA-256 mismatch for downloaded {name}")
                os.link(stage, destination)
                return
        except (HTTPError, URLError, TimeoutError) as exc:
            status = getattr(exc, "code", 0)
            if attempt == 2 or (400 <= status < 500 and status not in (408, 429)):
                raise
            time.sleep(2 ** (attempt + 1))


def verify(folder, verify_only=False):
    folder = folder.resolve()
    if not verify_only and folder.is_relative_to(ROOT):
        raise ValueError("Choose a private data directory outside this checkout")
    files = inventory()
    restored = size = 0
    missing = []
    for name, expected in sorted(files.items()):
        target = folder / name
        if target.resolve() != target:
            raise ValueError(f"Unexpected link for {name}")
        if not target.exists():
            if verify_only:
                missing.append(name)
                continue
            download(target, name, expected)
            restored += 1
        if not target.is_file() or digest(target) != expected:
            raise ValueError(f"Local file differs from frozen SHA-256 for {name}")
        size += target.stat().st_size
    if missing:
        raise ValueError(f"Missing {len(missing)} files, starting with {missing[0]}")
    if size != TOTAL_BYTES:
        raise ValueError("Verified byte count differs from the frozen release")
    return {"release": RELEASE, "files": len(files), "bytes": size, "restored": restored}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Private directory containing the individual review folders")
    parser.add_argument("--verify-only", action="store_true", help="Read local files only, without network or writes")
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.folder, args.verify_only), indent=2))
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"Archive check failed: {exc}\n")
