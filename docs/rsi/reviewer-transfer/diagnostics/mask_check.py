"""Repeat decisions with every terminal outcome inverted, using public data."""
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from bench import plan
from unlock import INPUTS, RULES, inputs, load, need, pack


def challenge():
    batches = inputs(INPUTS)
    n = 0
    for batch in batches:
        for rows in batch["rows"]:
            for _, y in rows:
                y[16:] = [1-k for k in y[16:]]
                n += len(y[16:])
    actions = plan(load(), batches)
    expected = json.loads(RULES.read_bytes())["periods"]
    # Round-trip sequences through the canonical JSON representation.
    need(pack(actions) == pack(expected))
    print(n, "terminal labels inverted, all feature digests, quotas and actions unchanged")


if __name__ == "__main__":
    challenge()
