"""Deterministic synthetic differential check, never a scientific endpoint."""
from collections import Counter
from hashlib import sha256
import itertools
import sys

import rank_data as d
import reference_walk as w
from test_batch_walk import random_rule, verify
from test_reference_walk import questions
from transport import need, pack, write

OUTPUT = d.ROOT / "synthetic.json"
EXPECTED = "d0beed762516d63072e1192894d90b768a9d5901c625da21064b51a1f73b4c5f"


def compare():
    ref = d.Reference(questions(2525, 24))
    bank = d.Support(questions(222, 64))
    h = sha256()
    actions = Counter()
    n = 0
    grid = itertools.product(("learned", "first", "fixed"), ("aligned", "shift", "empty"),
                             (True, False))
    for i, (query, memory, common) in enumerate(grid):
        trials = [random_rule(147*i+j) if (i+j)%6 else None for j in range(5)]
        v = verify(ref, bank, "evaluate", trials, w.Condition(query, memory), common, None)
        h.update(v.astype("<i2").tobytes())
        actions.update(map(int, v[:, :, 8].ravel()))
        n += v.shape[0]
    need(min(actions.values()) >= 1 and len(actions) == 3)
    need(h.hexdigest() == EXPECTED)
    return dict(dtype="synthetic", scenarios=n, decisions=n*5, fields=n*5*14,
                actions=[actions[i] for i in range(3)], trace=h.hexdigest(),
                numpy=d.np.__version__)


if __name__ == "__main__":
    need(sys.argv[1:] in (["--write"], ["--check"]))
    result = compare()
    if sys.argv[1] == "--write":
        write(OUTPUT, result)
    need(pack(result) == OUTPUT.read_bytes())
    print(result)
