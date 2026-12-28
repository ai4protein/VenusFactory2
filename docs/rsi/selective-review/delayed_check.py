"""Three sequential screening stages with a paired last-event ablation.

Only the scoring section can see all labels of the two final proposal pools
and the four target pools. The returned counts describe one episode and seed.
"""

from fractions import Fraction
from random import Random

import alarm
import rounds
from agent.scientist.evidence_lab.active_screening import delayed


_CHANNEL = {"adopt": "e", "hold": "f", "revert": "w"}


def _need(condition):
    if not condition:
        raise ValueError("Invalid delayed screening diagnostic")


def _run(program, parent, pools, split, seed):
    session, state, stats, flipped = rounds.acquire(
        program, parent, pools, split, seed, verify=True)
    readings = session.readings
    _need(not flipped and session.state == parent and len(readings) == len(pools))
    rng = Random(seed)
    _need(all(r.request.seed == rng.getrandbits(64) for r in readings))
    # Replay using only the requested bits, including the observed probabilities.
    _need(rounds.replay(program, parent, readings, split) == (state, session.candidate, stats))
    return state, readings, stats


def _snapshot(rows, left, right):
    # Freeze both lists for every pool before looking at any audit outcomes.
    return [(frozenset(left.choose(pool)), frozenset(right.choose(pool)))
            for pool in rounds.matrices(rows)]


def _hits(rows, choices):
    totals = [0, 0]
    for pool, lists in zip(rows, choices, strict=True):
        labels = [row[6] for row in pool]
        _need(all(type(y) is int and y in (0, 1) for y in labels))
        for j, indices in enumerate(lists):
            totals[j] += sum(labels[i] for i in indices)
    return totals


def check(program, support, target, episode, rep) -> dict:
    """Audit one frozen program. Positive gain favors retaining the last event.

    The denominator for exposure to w is s2_revert. A positive estimate is
    counted separately in w_nonzero. All channel-specific counts and gains
    are zero outside the corresponding actual second decision. Within each
    channel, harm and other partition the paths by the strict full-pool loss
    of the second decision. Other includes ties and beneficial decisions.
    """
    _need(type(program) is rounds.Program and type(support) is list and len(support) == 10)
    _need(type(episode) is int and 0 <= episode < 32 and type(rep) is int and 0 <= rep < 8)
    seed = 1300000 + 100 * episode + 3 * rep
    first, _, _ = _run(program, rounds.Versions(), support[:3], 1, seed)
    parent, _, options = _run(program, first, support[3:6], 1, seed + 1)
    action, displaced, offered = parent.last
    channel = _CHANNEL[action]
    stripped = rounds.Versions(parent.active, parent.earlier)
    full, observed, full_stats = _run(program, parent, support[6:], 2, seed + 2)
    ablated, control, control_stats = _run(program, stripped, support[6:], 2, seed + 2)
    # Changing the proposal may also change check sampling. Do not condition
    # the effect on the two branches having drawn identical check rows.
    _need(observed[:2] == control[:2])
    signals = delayed(parent, observed[:2])
    _need(all(stats[c] == signals[c] for stats in full_stats for c in signals))
    _need(all(stats[c] == 0 for stats in control_stats for c in signals))
    _need(all(signals[c] == 0 for c in signals if c != channel))
    if not signals[channel]:
        _need(observed == control and full == ablated)

    # The hold diagnostic uses the declined offer, not the best action in
    # hindsight. For both kinds of switch compare to the displaced incumbent.
    reference = offered if action == "hold" else displaced
    proposals = _snapshot(support[6:8], reference, parent.active)
    estimate = Fraction()
    for reading, (alternative, actual) in zip(observed[:2], proposals, strict=True):
        req = reading.request
        for i, y in zip(req.pair, reading.labels, strict=True):
            difference = int(i in alternative) - int(i in actual)
            estimate += (2*y - 1) * difference / (4 * req.pi[i])
    _need(signals[channel] == max(0, estimate))

    # Scoring only. All four sessions and both terminal decisions are closed.
    _need(type(target) is list and len(target) == 4)
    terminal = _snapshot(target, full.active, ablated.active)
    counterfactual, realized = _hits(support[6:8], proposals)
    hits, ablated_hits = _hits(target, terminal)
    harm = counterfactual > realized
    positive = estimate > 0
    lists = sum(a != b for a, b in terminal)
    gain = hits - ablated_hits
    changed = int(full.last[0] != ablated.last[0])
    result = dict(
        s2_can_adopt=int(options[0]["allowed"]), s2_can_revert=int(options[1]["allowed"]),
        offer_changed=int(full.last[2] != ablated.last[2]), action_changed=changed,
        active_changed=int(full.active != ablated.active), lists_changed=lists,
        any_list_changed=int(lists > 0), hits=hits, ablated_hits=ablated_hits, gain=gain,
        check_pairs_changed=sum(x.request.pair != y.request.pair for x, y in
                                zip(observed[2:], control[2:], strict=True)),
        replayed_stages=4,
    )
    for name, c in _CHANNEL.items():
        scope = int(action == name)
        result["s2_" + name] = scope
        result[c + "_nonzero"] = scope * positive
        result[c + "_harm"] = scope * harm
        result[c + "_both"] = scope * (harm and positive)
        result[c + "_gain"] = scope * gain
        result[c + "_harm_gain"] = scope * harm * gain
        result[c + "_other_gain"] = scope * (not harm) * gain
        result[c + "_harm_change"] = scope * harm * changed
        result[c + "_other_change"] = scope * (not harm) * changed
    audit = alarm.measure(support[6:8], proposals, observed[:2], counterfactual-realized, positive)
    for c in _CHANNEL.values():
        for label, value in audit.items():
            result[c + "_" + label] = int(c == channel)*value
    exposed = result["s2_revert"]
    result.update(w_action_changed=exposed * changed, w_lists_changed=exposed * lists,
                  w_any_list_changed=exposed * int(lists > 0),
                  w_better=exposed * (gain > 0), w_worse=exposed * (gain < 0))
    return result
