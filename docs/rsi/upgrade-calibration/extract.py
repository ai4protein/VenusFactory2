"""Project the earlier development records into a directory with no test costs."""
from hashlib import sha256
import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parent.parent / "feedback-operator"
ARMS = ("parent", "paired", "mixed", "pooled")


def project(matrix):
    return {arm: {str(i): matrix[arm][str(i)][:50] for i in range(1, 25)}
            for arm in ARMS}


def extract(destination):
    source = json.loads((ROOT / "decisions.json").read_bytes())["histories"]
    keep = {str(i): [state["retained"] for state in source[str(i)]] for i in range(1, 13)}
    records = {"learners": keep}
    for key, filename in [("topics", "forks/losses.json"),
                          ("evidence", "replication/fork_losses.json")]:
        records[key] = project(json.loads((ROOT / filename).read_bytes()))
    data = json.dumps(records, sort_keys=True, separators=(",", ":")).encode() + b"\n"
    with destination.open("xb") as fp:
        fp.write(data)
    print(sha256(data).hexdigest())


if __name__ == "__main__":
    extract(Path(sys.argv[1]))
