"""Full synthetic dry run with synthetic labels withheld until decisions are checked."""
from collections import Counter
from hashlib import sha256
from random import Random
import sys

import numpy as np

from literature_http import HERE, need, pack, put, sha
import decision_quality as q
import edit_choices as choose
import edit_statistics as stat
import read_choices
import read_quality
import read_statistics
from test_edit_schedule import simulate, teaching
from shortlists import Document, Marked

N = 48
SEED = 2645


def cases(rng, endpoint, n=N):
    for i in range(n):
        vectors = [Document.load([[rng.randrange(0, 1001) for j in range(12)] for z in range(80)])
                   for _ in range(2)]
        area = rng.getrandbits(80)
        if (i + endpoint) % 8 == 0:
            area = 0
        yield Marked(vectors[0], area), vectors[1]


def compute():
    training, controls, _ = teaching()
    trial, slots = simulate(training)
    archive = trial.release()
    authors = archive["assignments"]
    need(len(slots) == len(archive["examples"]) == 216)
    need(len({r["case"] for r in slots}) == 216)
    need(all(archive["examples"][r["case"]]["request"] == r["request"] for r in slots))
    blocks = choose.blocks(training.programs, authors)
    context = choose.Evaluation(training.fit, controls)
    alternate = read_choices.Checker(training.base, authors, training.reference.fit)
    rng = Random(SEED)
    groups = tuple((i % 24) for i in range(N))
    missing = tuple(i % 5 == 0 for i in range(N))
    data = {}
    stamps = sha256(), sha256()
    count = 0
    for endpoint, name in enumerate(("keyword", "title")):
        panels = []
        for first, target in cases(rng, endpoint):
            copies = []
            for b, block in enumerate(blocks):
                main = context.evaluate(block, first, target)
                alt = alternate.read(b, first.document.vectors, first.mask, target.vectors)
                need(pack(main) == pack(alt))
                need(pack(choose.paths(main)) == pack(read_choices.extract(alt)))
                stamps[0].update(pack(main))
                stamps[1].update(pack(alt))
                copies.append(main)
                count += 1
            limits = choose.c.bounds([choose.paths(z) for z in copies])
            panels.append((copies, limits))
        data[name] = panels
        print("synthetic paths", name, count, flush=True)
    need(stamps[0].digest() == stamps[1].digest() and count == 1152)
    estimates, reads = [], []
    for name, cells in data.items():
        scores = []
        for j, (copies, limits) in enumerate(cells):
            # Generate labels only after both assessment panels and their bounds have been checked.
            mask = rng.getrandbits(80)
            if j == 0:
                mask = 0
            if j == 1:
                mask = q.ALL
            row = []
            for panel in copies:
                direct = q.score(panel, mask)
                alt = read_quality.tally(panel, mask)
                need(alt == direct["values"])
                need(read_quality.test_values(alt) == direct["contrasts"])
                row.append(direct["contrasts"])
            for test, change in zip(choose.c.TESTS, map(sum, zip(*row)), strict=True):
                if test.group != "errors":
                    lo, hi = limits[test.description]
                    need(lo <= change <= hi)
            scores.append(row)
        effects = np.asarray(scores, dtype=np.int64).transpose(1, 0, 2)
        report = stat.analyze(stat.Panel(name, groups, missing), effects)
        reads.append(read_statistics.verify(report, effects, groups, missing, name))
        estimates.append(report)
        print("artificial task fully read back", name, flush=True)
    decision = stat.joint(estimates, True)
    state = dict(synthetic_only=True, real_article_count=0, model_calls=0, seed=SEED, slots=len(slots),
                 scheduled_status=Counter(x["status"] for x in slots), batches=len(trial.jobs),
                 opportunities=sha(pack(slots)), submission_record=sha(pack(archive)),
                 longest_input=max(len(x) for x in trial.messages.values()), cases=count, arms=len(choose.c.ARMS),
                 traces=stamps[0].hexdigest(), independent=stamps[1].hexdigest(),
                 draws=stat.DRAWS, contrasts=120, readback=reads, checks=sha(pack([estimates, decision])))
    return pack(state)


if __name__ == "__main__":
    need(sys.argv[1:] in (["--record"], ["--check"]))
    path = HERE / "rehearsal.json"
    new = sys.argv[1] == "--record"
    if new:
        need(not path.exists())
    print("synthetic rehearsal", put(path, compute(), new))
