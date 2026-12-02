"""Find installable Harness updates from official release channels. No binaries are downloaded."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

from packaging.version import Version

ROOT = Path(__file__).resolve().parents[2]
PINS = ROOT / "configs/harness/versions.json"
NPM = {"codex": "@openai/codex", "claude-code": "@anthropic-ai/claude-code", "kimi-code": "@moonshot-ai/kimi-code"}
DEEPSEEK = "deepseek-harness"
HARNESSES = (*NPM, DEEPSEEK)
STABLE = r"(?:0|[1-9]\d*)(?:\.(?:0|[1-9]\d*)){2}"


def fetch(url):
    req = Request(url, headers={"User-Agent": "VenusFactory-Harness-Release-Check"})
    with urlopen(req, timeout=20) as response:
        data = response.read(8_000_001)
    if len(data) > 8_000_000:
        raise ValueError("Release metadata exceeds size limit")
    return json.loads(data)


def eligible(name, version):
    pattern = STABLE + (r"(?:rc(?:0|[1-9]\d*))?" if name == DEEPSEEK else "")
    return isinstance(version, str) and re.fullmatch(pattern, version, flags=re.ASCII) is not None


def upstream(name, load):
    if name == DEEPSEEK:
        index = load("https://pypi.org/pypi/deepseek-harness-sdk/json")
        versions = sorted((Version(v) for v, files in index["releases"].items()
                           if files and any(not f["yanked"] for f in files)), reverse=True)
        stable = next((str(v) for v in versions if re.fullmatch(STABLE, str(v))), None)
        rc = next((str(v) for v in versions if v.pre and v.pre[0] == "rc" and eligible(name, str(v))), None)
        preview = next((str(v) for v in versions if v.pre and v.pre[0] in {"a", "b"}), None)
        return stable or rc, {"stable": stable, "rc": rc, "preview": preview}

    package = NPM[name]
    info = load("https://registry.npmjs.org/" + quote(package, safe="@") + "/latest")
    if info["name"] != package:
        raise ValueError("Unexpected npm package")
    candidate = info["version"]
    if not eligible(name, candidate):
        raise ValueError("Official latest tag does not identify a stable semantic version")
    if name == "kimi-code":
        # This monorepo publishes desktop and canary releases under unrelated tags.
        tag = package + "@" + candidate
        release = load("https://api.github.com/repos/MoonshotAI/kimi-code/releases/tags/" + quote(tag, safe=""))
        if release["tag_name"] != tag or release["prerelease"] or release["draft"]:
            raise ValueError("Kimi stable release tag is not confirmed")
        assets = {a["name"] for a in release["assets"]}
        for arch in ("x64", "arm64"):
            archive = f"kimi-code-linux-{arch}.zip"
            if not {archive, archive + ".sha256"} <= assets:
                raise ValueError(f"Kimi release is missing the Linux {arch} archive or checksum")
    return candidate, {"stable": candidate}


def check(name, pinned, load=fetch):
    row = {"harness": name, "pinned": pinned, "candidate": None}
    if not eligible(name, pinned):
        raise ValueError(f"Invalid pin for {name}")
    try:
        candidate, channels = upstream(name, load)
        row.update(candidate=candidate, channels=channels)
        if candidate is None:
            status = "no_eligible_release"
        elif Version(candidate) > Version(pinned):
            status = "update"
        elif Version(candidate) == Version(pinned):
            status = "current"
        else:
            status = "ahead"
    except (OSError, ValueError, KeyError, TypeError) as exc:
        status = "upstream_error"
        row["error"] = f"{type(exc).__name__}: {exc}"
    return {**row, "status": status}


def replace_pin(path, name, candidate):
    pins = json.loads(path.read_text())
    if not eligible(name, candidate) or Version(candidate) <= Version(pins[name]):
        raise ValueError("Candidate must be an eligible upgrade")
    pins[name] = candidate
    path.write_text(json.dumps(pins, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Write the discovery report as JSON")
    parser.add_argument("--harness", choices=HARNESSES, help="Limit discovery to one harness")
    args = parser.parse_args()
    pins = json.loads(PINS.read_text())
    if set(pins) != set(HARNESSES):
        raise ValueError("Harness version manifest does not match the supported release sources")
    rows = [check(name, pins[name]) for name in ([args.harness] if args.harness else HARNESSES)]
    report = json.dumps(rows, indent=2)
    print(report)
    if args.output:
        args.output.write_text(report + "\n")
    return int(any(row["status"] == "upstream_error" for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
