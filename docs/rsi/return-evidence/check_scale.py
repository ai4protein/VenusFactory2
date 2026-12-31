"""Offline pressure test for 12 x 524 x 60 integer comparisons, with no study data."""
from collections import Counter
from fractions import Fraction
from time import monotonic

import numpy as np
import paired_edits as trial
import read_effects as display
from archive_client import need, pack, sha


def panel(name, journals, retained, kept):
    # Synthetic group sizes one to six, all unlike the original list of journals.
    sizes = [1] * journals
    for i in range(1, 6):
        sizes[i] += i
    remainder = 524 - sum(sizes)
    for i in range(10, 10 + remainder):
        sizes[i] += 1
    groups = [k for k, n in enumerate(sizes) for _ in range(n)]
    omit = [True] * len(groups)
    for j in range(kept):
        omit[groups.index(j)] = False
    for pos in [i for i, key in enumerate(groups) if omit[i] and key < kept][:retained - kept]:
        omit[pos] = False
    obj = trial.stats.Panel(name, tuple(groups), tuple(omit))
    need(len(groups) == 524 and omit.count(False) == retained and len(obj.parts(True)) == kept)
    need(set(Counter(groups).values()) == set(range(1, 7)))
    return obj


def main():
    panels = [panel("keyword", 369, 130, 123), panel("title", 370, 137, 125)]
    trials = []
    for i, p in enumerate(panels):
        start = monotonic()
        rng = np.random.Generator(np.random.PCG64(278012 + i))
        data = rng.integers(-320, 321, size=(12, 524, 60), dtype="int64")
        data[:, :, 0] = 0
        data[:, :, 1] = -1
        data[:, :, 2] = 1
        data[:, :, 3] = -320
        data[:, :, 4] = 320
        data[:, :, 5] = 0
        data[0, 0, 5] = 1
        data[6:, :, 6] = -2
        data[:6, :, 6] = 3
        decoded, copy = display.decode(display.encode(p, data), p.endpoint)
        need(p == decoded and np.array_equal(data, copy))
        report, signature = trial.infer(p, copy)
        tests = report["tests"]
        need([x["passed"] for x in tests[:7]] == [False, False, True, False, True, False, False])
        need(tests[0]["estimate"] == 0 and tests[5]["estimate"] > 0 and not tests[5]["checks"]["leave_out"])
        need(not tests[6]["checks"]["unaffected"])
        # Recompute all 60 mean contrasts without using the panel weights.
        for clean, key in ((False, "estimate"), (True, "no_shared_author")):
            ids = [k for k, omit in enumerate(p.omit) if not (omit and clean)]
            runs = Counter(p.groups[k] for k in ids)
            sums = data.sum(axis=0)
            for col, row in enumerate(tests):
                num = sum(Fraction(int(sums[k, col]), runs[p.groups[k]]) for k in ids)
                need(row[key] == float(num / (len(runs) * 12 * 80)))
        trials.append(report)
        print("Synthetic only", p.endpoint, len(p.groups), len(p.parts()), "reduced", len(p.parts(True)),
              "seconds", round(monotonic() - start, 2), "numerics", signature, "receipt", sha(pack(report)),
              flush=True)
    need(not trial.stats.joint(trials, True)["system"])


if __name__ == "__main__":
    main()
