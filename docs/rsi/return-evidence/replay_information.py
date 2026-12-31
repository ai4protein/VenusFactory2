"""Decompose explicit score information on the fixed menus. Targets are never inputs."""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
import multiprocessing
import sys

from archive_client import HERE, document, home, need, pack, put, read, sha
import assessment_inputs as source
import choice_archive as archive
import paired_edits as trial
from read_signal import ARMS
import decision_trace as trace

alt = trial.second.alt
lists = trial.first.t.lists
PLAN = "d75f6eff62a2c55a7a4096769c5f77987e94ff2d610a101bd7e0c25352f74a2e"
SETTINGS = ("Z", "C", "M", "P", "U", "J")
SHAPE = (12, 9, 2, 6, 5)
WIDTH = 12 * 9 * 2 * 6 * 5
RECORD = HERE / "information.lock"
VERIFIED = HERE / "information_verified.lock"
LOCAL = None


def tied(row):
    """Only contrasts matter. Keep unavailable options unavailable."""
    need(row[0] is not None)
    return tuple(None if x is None else row[0] for x in row)


def views(menus, sheets):
    result = []
    for t, seats in enumerate(menus, 1):
        event = trace.evidence(t, seats, sheets)
        past = tuple(map(tied, event.history))
        common = t, event.now, event.prior, event.overlap
        fields = (trace.a.Offer(*common, ()).features(),
                  trace.a.Offer(*common, past).features(), event.features())
        delayed = tuple(None if i is None else sheets[i].hits[2 * t - 1] for i in seats)
        result.append((fields, delayed))
    return result


def primary(rule, inputs):
    """Construct the intervention on the counts underlying each feature."""
    paths = []
    for previous, update in ((0, 0), (1, 0), (1, 1), (2, 1), (1, 2), (2, 2)):
        votes, memory = [], (0, 0)
        for t, (options, delayed) in enumerate(inputs, 1):
            shown = options[previous]
            move = trace.choose(trace.ranking_scores(rule, shown, memory))
            votes.append(move)
            if update:
                hits = tied(delayed) if update == 1 else delayed
                result = trace.a.Closed(t, move, hits)
                memory = trace.a.learner_step(rule, shown, memory, result)
        paths.append(votes)
    return paths


def secondary(rule, inputs):
    """Operate on the four historical features directly with the second interpreter."""
    paths = {key: [] for key in SETTINGS}
    buffers = dict.fromkeys(SETTINGS, (0, 0))
    for _, observed, outcomes in inputs:
        for key in SETTINGS:
            offered = observed
            if key not in ("P", "J"):
                offered = {k: dict(row, x=0, d=0, h=0, q=0 if key == "Z" else row["q"])
                           for k, row in observed.items()}
            move, _, args = alt.verdict(rule, offered, buffers[key], False)
            paths[key].append(move)
            if key in ("M", "P", "U", "J"):
                grades = outcomes
                if key in ("M", "P"):
                    grades = tuple(0 if y is not None else None for y in outcomes)
                buffers[key] = alt.advance(rule, args, buffers[key], move, grades)
    return [paths[key] for key in SETTINGS]


def reference(frames):
    """Pass only the original menus, decisions and delayed observations to a worker."""
    need(len(frames) == 12)
    return [(row["common"]["menus"], row["common"]["delayed"],
             [row["edits"][arm]["judgment"] for arm in ARMS]) for row in frames]


def check(actions, menus, original):
    need(len(actions) == 6 and len(menus) == 5)
    need([actions[-1], actions[0]] == [list(opt) for opt in original])
    need(len({a[0] for a in actions}) == 1)
    for path in actions:
        need(all(type(a) is int and a in (0, 1, 2) and menu[a] is not None
                 for a, menu in zip(path, menus, strict=True)))


class Reader:
    def __init__(self, actors, independent):
        fit, _, specification, common, assignments = actors
        self.independent = independent
        if independent:
            self.offer = specification["formulas"]
            self.orders = specification["orders"]
            self.by = {(x["block"], x["arm"]): x["edits"] for x in assignments}
            self.rules = set(self.offer) | {alt.BASE["rank"]}
            examples = [(o.document.vectors, o.mask) for o in fit]
            self.priors = {k: alt.fitting_precision(k, examples) for k in self.rules}
        else:
            self.blocks = trial.first.blocks(common, assignments)
            self.rules = {r.rank for block in self.blocks for r in block.common}
            self.priors = {r: lists.prior(r, fit) for r in self.rules}
        need(len(self.rules) in (5, 6))

    def reconstruct(self, observed, expected):
        if self.independent:
            reports = {k: alt.checklist(k, observed.document.vectors, observed.mask, w)
                       for k, w in self.priors.items()}
        else:
            reports = {r: lists.support(r, observed, w) for r, w in self.priors.items()}
        result = bytearray()
        for b, (menus, delayed, original) in enumerate(expected):
            if self.independent:
                seq = [alt.BASE["rank"], *(self.offer[i] for i in self.orders[b])]
                sheets = [reports[v] for v in seq]
                inputs = [alt.views(t, menu, sheets, False) for t, menu in enumerate(menus, 1)]
                need([list(v[2]) for v in inputs] == list(map(list, delayed)))
            else:
                block = self.blocks[b]
                sheets = [reports[r.rank] for r in block.common]
                inputs = views(menus, sheets)
                need([list(v[1]) for v in inputs] == list(map(list, delayed)))
            for a, name in enumerate(ARMS):
                if self.independent:
                    x, y = self.by[b, name]
                    pair = x or alt.BASE, y or x or alt.BASE
                else:
                    pair = block.available(a)
                for rule, base in zip(pair, original[a], strict=True):
                    paths = secondary(rule, inputs) if self.independent else primary(rule, inputs)
                    check(paths, menus, base)
                    for step in paths:
                        result.extend(step)
        need(len(result) == WIDTH)
        return bytes(result)


def initialize(actors, independent):
    global LOCAL
    need(LOCAL is None)
    LOCAL = Reader(actors, independent)


def worker(args):
    number, observed, expected = args
    return number, LOCAL.reconstruct(observed, expected)


def batch(actors, records, observed, independent, workers=4, progress=False):
    """Only five factual menus, endpoint votes and first-article observations reach workers."""
    from itertools import islice
    need(1 <= workers <= 4 and set(observed) == set(range(783, 783 + len(observed))))
    payload = bytearray()
    count = 0
    with ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("spawn"),
                             initializer=initialize, initargs=(actors, independent)) as pool:
        stream = ((i, observed[i], reference(row)) for i, row in records)
        while block := list(islice(stream, 16)):
            for i, votes in pool.map(worker, block):
                need(i == 783 + count and len(votes) == WIDTH)
                payload.extend(votes)
                count += 1
            if progress and (count % 128 == 0 or count == len(observed)):
                print("information", count, "of", len(observed), flush=True)
    need(count == len(observed))
    return bytes(payload)


def private():
    return home() / "information.bin"


def methods():
    files = ("INFORMATION.md", "replay_information.py", "read_information.py",
             "score_information.py", "test_information.py")
    keys = {k: sha(read(HERE / k)) for k in files}
    need(keys["INFORMATION.md"] == PLAN)
    return keys


def describe(votes, n, confirmed, sources):
    need(len(votes) == n * WIDTH and max(votes) <= 2)
    first_changes = 0
    totals = [0] * len(SETTINGS)
    for i in range(0, len(votes), 30):
        start = votes[i]
        for j in range(6):
            first_changes += votes[i + j * 5] != start
            totals[j] += sum(votes[i + j * 5 + t] != votes[i + 10 + t] for t in range(1, 5))
    need(first_changes == totals[2] == 0)
    return dict(confirmed=confirmed, files=sources, n=n, dimensions=[n, *SHAPE], settings=list(SETTINGS),
                selectors=list(ARMS), private=sha(votes), different_from_M=totals, choices=len(votes))


def reconstruct(confirmed, sources, independent):
    frozen = archive.confirmed(confirmed)
    release, plan = source.available(frozen["support"])
    actors, _ = source.make_actors(plan)
    details = document(source.VIEW.STATUS, plan["positions"])
    raw = document(source.VIEW.private("support"), details["data"]["support"])
    bits = document(source.labels("support"), release["labels"])
    labels = source.marked(bits, plan["count"], "support")
    need(set(raw) == set(bits) and all(set(r) == {"support"} for r in raw.values()))
    checked = {i: lists.Marked(lists.Document.load(raw[str(i)]["support"]), mask) for i, mask in labels.items()}
    payload = batch(actors, archive.restore(frozen), checked, independent, progress=True)
    return payload, describe(payload, frozen["n"], confirmed, sources)


def load_votes(pin):
    seal = document(VERIFIED, pin)
    first = document(RECORD, seal["record"])
    need(seal == dict(record=seal["record"], independent=True, choices=first["choices"],
                      confirmed=first["confirmed"], private=first["private"]))
    contents = read(private(), first["private"])
    need(first == describe(contents, first["n"], first["confirmed"], methods()))
    need(document(source.CHECKED, first["confirmed"])["cells"] == 12 * first["n"])
    return contents, first


def run(args):
    need(len(args) == 2)
    mode, key = args
    if mode == "--check":
        _, record = load_votes(key)
        print("verified", record["choices"], "votes", record["dimensions"])
        return
    need(mode in ("--record", "--confirm"))
    need(not any(p.exists() for p in (source.TARGET, source.RESULTS, source.labels("target"), VERIFIED)))
    keys = methods()
    if mode == "--record":
        need(not private().exists() and not RECORD.exists())
        blob, meta = reconstruct(key, keys, False)
        put(private(), blob)
        print("choices", meta["choices"], put(RECORD, pack(meta)))
        return
    first = document(RECORD, key)
    need(first["files"] == keys)
    raw, again = reconstruct(first["confirmed"], keys, True)
    need(first == again and read(private(), first["private"]) == raw)
    check = dict(record=key, independent=True, choices=len(raw),
                 confirmed=first["confirmed"], private=first["private"])
    print("independent", put(VERIFIED, pack(check)))


if __name__ == "__main__":
    run(sys.argv[1:])
