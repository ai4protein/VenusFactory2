"""Replay the repository test selection used for the reset study."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]


def main():
    plan = json.loads((ROOT/"docs/rsi/sibling-study/test-files.json").read_bytes())
    tests = plan["regression"] + plan["focus"] + [
        "tests/rsi/test_salience_policy.py",
        "tests/rsi/test_matched_votes.py",
        "tests/rsi/test_revision_rule.py",
    ]
    if len(set(tests)) != len(tests) or not all(
        name.startswith("tests/") and ".." not in Path(name).parts and
        name.endswith(".py") and (ROOT/name).is_file() for name in tests
    ):
        raise ValueError("Unexpected test selection")
    print(len(tests), "test files", flush=True)
    subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-rs", "-p", "no:cacheprovider",
                    *tests], check=True, cwd=ROOT)


if __name__ == "__main__":
    main()
