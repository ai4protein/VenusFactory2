"""Rebuild the scientific record from the public offers and proposed trees.

This check is independent of the execution and reporting code. Prompt digests
establish consistency with the reconstructed inputs. They cannot authenticate
the service or the private replies. Schedule and receipt checks belong elsewhere.
"""

from fractions import Fraction as Q
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
from typing import NamedTuple

from second_gate import decide


_ROOT = Path(__file__).resolve().parent
_SOURCE = "acce4c1f504bc00ac11d2457d38cf0a469b1913829b879a8a16bf4eed11cf4fa"
_INITIAL = {stage: ["add", "u", ["mul", "n", "avg"]] for stage in ("entry", "keep")}
_CONTROLS = {
    "initial": _INITIAL,
    "fixed": {"entry": "u", "keep": "u"},
    "accept": {"entry": 1, "keep": 1},
    "withdraw": {"entry": 1, "keep": 0},
    "refuse": {"entry": 0, "keep": 0},
}
_ARMS = ("linked", "masked", "reassigned")


def _wire(obj):
    return (json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n").encode()


def _same(actual, expected, where):
    """Report the first discrepancy without echoing any untrusted data."""
    if type(actual) is type(expected):
        if type(expected) is dict and actual.keys() == expected.keys():
            for key in expected:
                _same(actual[key], expected[key], f"{where}.{key}")
            return
        if type(expected) is list and len(actual) == len(expected):
            for i, item in enumerate(expected):
                _same(actual[i], item, f"{where}[{i}]")
            return
        if type(expected) not in (dict, list) and _wire(actual) == _wire(expected):
            return
    raise ValueError(f"Mismatch at {where}")


def _episodes():
    raw = (_ROOT.parent / "version-links" / "transfer_offers.json").read_bytes().replace(
        b"\r\n", b"\n")
    if sha256(raw).hexdigest() != _SOURCE:
        raise ValueError("Public offer commitment changed")
    return [tuple(tuple(tuple(map(Q, row)) for row in wave) for wave in panel)
            for panel in json.loads(raw)]


def _reverse(panel):
    """Exchange the outer pair and the inner pair in each ordered wave."""
    changed = crossing = 0
    mixed = []
    for wave in panel:
        order = sorted(range(4), key=lambda i: (wave[i][0] + wave[i][1], i))
        copy = list(wave)
        for i, j in ((order[0], order[3]), (order[1], order[2])):
            left, right = wave[i], wave[j]
            crossing += 2 * ((sum(left[:2]) > 0) != (sum(right[:2]) > 0))
            changed += 2 * (left[2:] != right[2:])
            copy[i] = left[:2] + right[2:]
            copy[j] = right[:2] + left[2:]
        mixed.append(tuple(copy))
    return tuple(mixed), dict(changed=changed, crossing=crossing)


def _choose(program, past, offer):
    x, y, b, c = offer
    trial, keep = decide(program, past, x, y, b)
    return x + y > 0, trial, keep, b, c


def _action(row):
    return ("A" if row[2] else "W") if row[1] else "R"


class _Panel(NamedTuple):
    audit: dict
    feedback: list
    means: tuple


def _play(program, panel):
    history = ()
    for wave in panel:
        # All four predictions condition on the same previous waves only.
        history += tuple(_choose(program, history, offer) for offer in wave)

    groups = {(e, t): [0, 0, 0] + [Q()] * 5 for e in range(2) for t in range(2)}
    mistakes = [0] * 4
    regret = [Q()] * 4
    ceiling, rewards = Q(), []
    for early, trial, keep, b, c in history:
        forecast = (b + keep*c)/2
        best_trial = max(b, b+c)/2
        ceiling += max(Q(), best_trial)
        paid = forecast * trial
        rewards.append(paid)
        # Wrong entry under the actual forecast can overlap with a keep error.
        # For regret, replace that forecast with the optimal continuation.
        counts = groups[early, b > 0]
        counts[0] += 1
        counts[1] += trial
        counts[2] += trial and not keep
        counts[-1] += paid
        prediction = [Q()] * 4
        prediction[int(trial)] = max(Q(), -forecast if trial else forecast)
        if trial:
            prediction[2 + int(keep)] = max(Q(), -c if keep else c)/2
        for i, cost in enumerate(prediction):
            counts[3+i] += cost
            mistakes[i] += cost > 0
        regret[int(trial)] += max(Q(), -best_trial if trial else best_trial)
        regret[2] += prediction[2]
        regret[3] += prediction[3]
    if sum(regret) + sum(rewards) != ceiling:
        raise ValueError("Regret does not reconcile with achievable return")

    feedback = [[e, t, *row[:3], *(round(float(x), 8) for x in row[3:])]
                for (e, t), row in groups.items()]
    audit = dict(gain=str(sum(rewards)), ceiling=str(ceiling), regret=list(map(str, regret)),
                 actions="".join(map(_action, history)),
                 forced="".join("1" if r[2] else "0" for r in history),
                 missed=mistakes[0], harmful_trial=mistakes[1], premature=mistakes[2],
                 harmful_keep=mistakes[3])
    # Warm-up contributes to the account and prompt, never to a replacement offer.
    means = tuple(sum(rewards[j:j+4])/4 for j in (4, 8, 12, 16))
    return _Panel(audit, feedback, means)


def _line(seq, arm, slots, rounds, stopped, prefix, score, mapping, seen):
    current = _INITIAL
    previous = action = None
    reports = [score(0, _wire(current)).feedback]
    checkpoints, path = [current], []
    past = {k: () for k in ("self", *_CONTROLS)}
    for g in range(1, rounds + 1):
        key = f"g{g}-s{seq}-" + ("common" if g == 1 else arm)
        halted = stopped and g == rounds
        if halted and key not in slots:
            continue
        receipt = slots[key]
        seen.add(key)
        context = dict(sequence=seq, revision=g, installed=current, previous=previous,
                       action=action, reports=reports)
        _same(receipt["prompt_sha256"], sha256(prefix + _wire(context)).hexdigest(),
              f"{key}.prompt_sha256")
        proposal = receipt["program"]
        if (proposal is None) != (receipt["error"] is not None):
            raise ValueError(f"Inconsistent delivery at {key}")
        # A halted revision has receipts but no scored decisions, even if some
        # deliveries from an earlier call wave in that revision were valid.
        if halted:
            continue

        control = score(g, _wire(current))
        base = sum(control.means[-2:])/2
        record = dict(slot=key, incumbent=current, before=control.audit, base=str(base),
                      after=None, offers=None, decisions={})
        action, paid = "F", base
        tested, candidate = current, control
        if proposal is not None:
            tested = proposal
            candidate = score(g, _wire(tested))
            offer = tuple(candidate.means[j] - control.means[j] for j in range(4))
            record.update(after=candidate.audit, offers=list(map(str, offer)))
            for name, rule in dict(self=current, **_CONTROLS).items():
                obs = _choose(rule, past[name], offer)
                past[name] += (obs,)
                record["decisions"][name] = [*obs[:3], str(obs[3]), str(obs[4])]
            action = _action(past["self"][-1])
            # Use absolute means rather than adding the reported difference.
            if action == "A":
                current = proposal
                paid = sum(candidate.means[-2:])/2
            elif action == "W":
                paid = (candidate.means[2] + control.means[3])/2

        if g < 5 and arm == "linked":
            reports.append(candidate.feedback)
        if g < 5 and arm == "reassigned":
            other = score(g, _wire(tested), True).feedback
            record["mapping"] = dict(mapping[g], different_report=other != candidate.feedback)
            reports.append(other)
        previous = proposal
        checkpoints.append(current)
        path.append(dict(record, action=action, installed=current, realized=str(paid)))
    if stopped:
        return path
    readout = []
    for rule in checkpoints:
        final = score(6, _wire(rule))
        readout.append(dict(audit=final.audit, value=str(sum(final.means)/4)))
    return dict(path=path, reports=reports, readout=readout)


def verify(report):
    """Return True or raise ValueError on a public replay discrepancy.

    Accept a full pilot report (including its lock) or the runner's dictionary.
    Check every issued prompt and the completed generations on early stops.
    """
    try:
        slots, stopped = report["slots"], report["stopped"]
        if type(stopped) is not bool or type(slots) is not dict or not slots:
            raise ValueError("Invalid run status or slots")
        rounds = max(int(s.split("-")[0][1:]) for s in slots) if stopped else 5
        if not 1 <= rounds <= 5:
            raise ValueError("Invalid generation")
        section = "partial" if stopped else "paths"
        if ("paths" if stopped else "partial") in report:
            raise ValueError("Conflicting partial and completed histories")
        paths = report[section]
        labels = {f"{s}-{a}" for s in range(3) for a in _ARMS}
        if type(paths) is not dict or paths.keys() != labels:
            raise ValueError("Unexpected writing sequences or interventions")
        prefix = (_ROOT / "loop.txt").read_bytes().replace(b"\r\n", b"\n")
        panels = _episodes()
        mixed, mapping = {}, {}
        for g in range(1, 5):
            mixed[g], mapping[g] = _reverse(panels[g])

        @lru_cache(maxsize=None)
        def score(g, code, reassigned=False):
            return _play(json.loads(code), mixed[g] if reassigned else panels[g])

        seen = set()
        for seq in range(3):
            for arm in _ARMS:
                line = f"{seq}-{arm}"
                expected = _line(seq, arm, slots, rounds, stopped, prefix, score, mapping, seen)
                _same(paths[line], expected, line)
        if seen != slots.keys():
            raise ValueError("Unmatched prompt")
    except (KeyError, IndexError, AttributeError, TypeError) as exc:
        raise ValueError("Incomplete public loop report") from exc
    return True
