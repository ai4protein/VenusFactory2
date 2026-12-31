"""Rehearse writing, both independent implementations, scoring and all draws without articles."""
import json
from random import Random
import sys
import zlib

import assess_panels as a
import index_inputs as i
import release_check as r
import recount
import verify_inference
from decision_trace import need
from shortlists import Marked, Document
from test_panel_inference import panel
from test_release_check import synthetic

OUTPUT = i.HERE / "simulation.json"


def pairs():
    rand = Random(523180)

    def document():
        return Document(tuple(tuple(rand.randrange(1001) for _ in range(12)) for _ in range(80)))

    return {n: (Marked(document(), rand.getrandbits(80)), document()) for n in range(226)}


def example():
    first = tuple(range(0, 216, 2))
    second = tuple(j for j in range(226) if j not in first)
    layout = dict(same=(first, panel("same")), other=(second, panel("other")))
    return *synthetic(), pairs(), layout


def exercise():
    source = example()
    print("synthetic responses complete", flush=True)
    compressed = []

    def record(b, raw):
        need(b == len(compressed))
        compressed.append(zlib.compress(raw, level=1))
        print("sealed", b, len(raw), i.sha(raw), flush=True)

    def compare(b, raw):
        need(zlib.decompress(compressed[b]) == raw)
        print("independent", b, i.sha(raw), flush=True)

    def digest(name, channel, raw):
        need(name in a.ORDER and channel in a.infer.VARIATION and len(raw) == 50_000 * 32 * 8)

    submitted, early = a.scope(*source, record)
    copies, limits, episodes = r.trace(*source, compare)
    need(submitted == copies and episodes == 2712)
    r.validate(limits, early[0])
    rand = Random(528022)
    truth = {n: 0 if n % 23 == 0 else rand.getrandbits(80) for n in range(226)}
    draws, public = a.after(source, truth, submitted, digest)
    final, curves, _, cells = public
    need(final["empty_targets"] == 10)
    verify_inference.check(json.loads(i.pack(cells)), json.loads(i.pack(final)), draws)
    print("standalone inference verified", flush=True)
    for k, (ids, frame) in source[-1].items():
        records = (dict(enumerate(json.loads(zlib.decompress(rec)))) for rec in compressed)
        n = recount.countercheck(records, truth, ids, frame, cells[k],
                                 curves["panels"][k], final["assessments"][k])
        need(n == 567)
        print("crossed summaries", k, n, flush=True)

    return dict(synthetic_only=True, article_count=0, model_calls=0, artificial_submissions=156,
                cases=episodes, verified=len(submitted) * 226, paths=189 * episodes,
                choices=submitted, independent=copies, draws=draws,
                reports={name: i.sha(i.pack(data)) for name, data in zip(
                    (*a.PRIMARY, *a.EFFECTS), (*early, *public), strict=True)})


def run(args):
    need(args in (["--record"], ["--verify"]))
    create = args == ["--record"]
    need(OUTPUT.exists() != create)
    raw = i.pack(exercise())
    i.store(OUTPUT, raw, create)
    print("simulation verified", i.sha(raw))


if __name__ == "__main__":
    run(sys.argv[1:])
