"""Score the six frozen votes on each common menu after the primary readback."""
from collections import Counter
from itertools import product
import sys

from archive_client import HERE, document, need, pack, put
import choice_archive as archive
import assessment_inputs as source
import replay_information as replay
import read_information as public
from read_signal import ARMS, PANELS, SAMPLES
from paired_edits import quality


def menu_scores(common, truth, independent):
    if independent:
        values = [sum(1 for j in range(80) if truth >> j & 1 and mask >> j & 1)
                  for mask in common["picks"]]
        return [tuple(None if x is None else values[x] for x in row) for row in common["menus"]]
    scores = quality.hits(common["picks"], truth)
    return [quality.candidates(scores, row) for row in common["menus"]]


def classify(action, scores, independent):
    if not independent:
        return quality.Decision(action, scores).error
    if all(x is None or x <= scores[action] for x in scores):
        return "optimal"
    if action == 0:
        return "missed"
    if scores[action] < scores[0]:
        return ("", "harmful_install", "harmful_return")[action]
    return "other"


def grade_turn(scores, moves, independent):
    need(len(moves) == 6 and len(scores) == 3 and scores[0] is not None)
    need(all(v in (0, 1, 2) and scores[v] is not None for v in moves))
    a, b = moves[2], moves[5]
    x, y = scores[a], scores[b]
    first = classify(a, scores, independent)
    second = classify(b, scores, independent)
    row = dict(n=1, install_legal=int(scores[1] is not None), return_legal=int(scores[2] is not None),
               changed=int(a != b), M_hits=x, J_hits=y)
    row["M_" + public.ACTS[a]] = row["J_" + public.ACTS[b]] = 1
    row["M_" + first] = row["J_" + second] = 1
    row[first + "_to_" + second] = 1
    row["better" if x < y else "worse" if x > y else "tied"] = 1
    if first != "optimal" and second == "optimal":
        row["repaired"] = 1
    if first == "optimal" and second != "optimal":
        row["introduced"] = 1
    row.update({"changed_from_M_" + k: 1 for k, v in zip(public.SETTINGS, moves, strict=True) if v != a})
    return row


def weights(panel, clean, independent):
    """Each retained journal contributes 60 units irrespective of size."""
    if independent:
        ids = [k for k, flag in enumerate(panel.omit) if not (clean and flag)]
        sizes = Counter(panel.groups[i] for i in ids)
        result = {i: 60 // sizes[panel.groups[i]] for i in ids}
    else:
        result = {i: 60 // len(group) for group in panel.parts(clean) for i in group}
    need(sum(result.values()) == len(panel.parts(clean)) * 60)
    return result


def tables(frames, matches, data, votes, independent=False, progress=False):
    need(set(frames) == set(PANELS))
    need(set(matches) == {i for ids, _ in frames.values() for i in ids})
    need(len(votes) == replay.WIDTH * len(matches) and max(votes) <= 2)
    outcomes = {}
    freq = {(*key, t): Counter(dict.fromkeys(public.FREQUENCIES, 0))
            for key in public.CASES for t in public.STEPS}
    cursor = 0
    for endpoint in PANELS:
        ids, panel = frames[endpoint]
        factors = {k: weights(panel, k != "all", independent) for k in SAMPLES}
        for sample, w in factors.items():
            for name, edit, b in product(ARMS, (1, 2), public.BLOCKS):
                outcomes[endpoint, sample, name, edit, b] = [80 * sum(w.values()), *([0] * 6)]
        for position, idx in enumerate(ids):
            i, rows = next(data)
            need(idx == i == 783 + cursor // replay.WIDTH and len(rows) == 12)
            weight = [(group, f[position]) for group, f in factors.items() if position in f]
            for b, row in enumerate(rows):
                common = row["common"]
                grades = menu_scores(common, matches[idx], independent)
                need(len(grades) == 5)
                for name, edit in product(ARMS, (1, 2)):
                    block = votes[cursor:cursor + 30]
                    cursor += 30
                    if independent:
                        paths = [list(block[k:k + 5]) for k in range(0, 30, 5)]
                        moves = list(zip(*paths, strict=True))
                        points = [sum(score[move] for score, move in zip(grades, path, strict=True))
                                  for path in paths]
                    else:
                        moves = [block[k::5] for k in range(5)]
                        points = [sum(grades[t][x[j]] for t, x in enumerate(moves)) for j in range(6)]
                        paths = [list(v) for v in zip(*moves, strict=True)]
                    original = row["edits"][name]["judgment"][edit - 1]
                    replay.check(paths, common["menus"], original)
                    transitions = [grade_turn(score, vote, independent)
                                   for score, vote in zip(grades, moves, strict=True)]
                    for sample, factor in weight:
                        k = endpoint, sample, name, edit
                        cells = outcomes[(*k, b)]
                        for j, score in enumerate(points, 1):
                            cells[j] += factor * score
                        for t, shift in enumerate(transitions, 1):
                            freq[(*k, t)].update(shift)
            if progress and ((position + 1) % 100 == 0 or position + 1 == len(ids)):
                print(endpoint, position + 1, "pairs with frozen votes graded", flush=True)
    need(next(data, None) is None and cursor == len(votes))
    return {public.TABLE: public.effects(public.summary(outcomes)), public.COUNTS: public.counts(freq)}


def run(args):
    need(len(args) == 3 and args[0] in ("--record", "--check"))
    create, verified, grades = args[0] == "--record", args[1], args[2]
    if create:
        need(not any(p.exists() for p in (public.LOCK, HERE / public.TABLE, HERE / public.COUNTS)))
    pairs, result, roles, primary, signal = public.inputs(grades)
    payload, evidence = replay.load_votes(verified)
    held = document(source.TARGET, result["outcomes"])
    need(held["role"] == "target" and held["independent"] is True)
    need(evidence["confirmed"] == held["previous"] and held["n"] == evidence["n"])
    sealed = archive.confirmed(held["previous"])
    need(document(source.CHECKED, held["previous"])["decisions"] == result["decisions"])
    _, plan = source.available(sealed["support"])
    need(plan["count"] == held["n"] and plan["assignment"] == result["assignment"])
    status = document(source.VIEW.STATUS, plan["positions"])
    groups = document(source.VIEW.private("groups"), status["data"]["groups"])
    matches = source.marked(document(source.labels("target"), held["labels"]), held["n"], "target")
    frames = source.frames(groups)
    for k, (ids, panel) in frames.items():
        filename = k + "_effects.json"
        review = document(HERE / filename, result["public"][filename])
        need(review["groups"] == list(panel.groups) and review["omit"] == list(panel.omit))
        need(len(ids) == roles[k]["pairs"])
    data = tables(frames, matches, archive.restore(sealed), payload, independent=not create, progress=True)
    public.inspect_tables(data, evidence, roles, primary, signal)
    keys = {k: put(HERE / k, v, create) for k, v in data.items()}
    receipt = dict(verified=verified, results=pairs["results"], grades=grades, public=keys)
    print("information decomposition", put(public.LOCK, pack(receipt), create))


if __name__ == "__main__":
    run(sys.argv[1:])
