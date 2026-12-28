"""Post hoc audit of delayed feedback during development.

Run from this directory with python -B -E -S -W error exposure_audit.py.
Each array in by_wave follows development waves 1 through 4. Wave g runs
G(g-1), probes its preceding action on new proposal pools, then supplies
the prompt for Gg. There is no subsequent probe of the wave 4 action.

The ablation conditions on the written program and observed draws. It
never advances the masked state, resamples, or regenerates a program.
Positive delayed estimates are alarms, not verified errors.
Effects count streams, including at most one score change per stream
among actions allowed in both runs. Writer counts use the rounded prompt.
"""

from collections import Counter
import json
from random import Random

import rounds
import writer


CHANNEL = {"adopt": "e", "hold": "f", "revert": "w"}


def _audit_step(count, program, state, rows, seed, shuffled):
    work, actual, scores, flipped = rounds.acquire(
        program, state, rows, 2, seed,
        shuffle=seed + 100000 if shuffled else None, verify=True,
    )
    trace = rounds.trace(work)
    summary = rounds.summary(work, actual, scores)
    count["streams"] += 1
    count["pairs"] += len(trace)
    count["discordant"] += sum(r["bits"][0] != r["bits"][1] for r in trace)
    count["flipped"] += flipped
    if shuffled:
        rng = Random(seed + 100000)
        changed = Counter(r["phase"] for r in trace
                          if rng.randrange(2) and r["bits"][0] != r["bits"][1])
        rounds.need(sum(changed.values()) == flipped)
        count["proposal_flips"] += changed["proposal"]
        count["check_flips"] += changed["check"]
    count["now_" + actual.last[0]] += 1

    expected = None
    if state.last is not None:
        prior, _, offer = state.last
        count["prev_" + prior] += 1
        expected = CHANNEL[prior]
        if prior == "hold" and offer not in (state.active, state.previous):
            count["prior_hold_eligible"] += 1

    # Use exact values before display rounding. Only the previous action's
    # channel can be positive. All six edit calls share the same delays.
    candidate, signals = rounds.propose(program, state, work.readings[:2])
    rounds.need(candidate == work.candidate)
    positive = False
    for channel in CHANNEL.values():
        value = signals[0][channel]
        rounds.need(value >= 0 and (channel == expected or value == 0))
        rounds.need(all(x[channel] == value for x in (*signals, *scores)))
        if value > 0:
            count["positive_" + channel] += 1
            positive = True

    # Preserve the incumbent and rollback stack. Reuse the exact observed
    # pairs, labels and inclusion probabilities from both phases.
    cleared = rounds.Versions(active=state.active, earlier=state.earlier, last=None)
    masked, proposal, other = rounds.replay(program, cleared, work.readings, 2)
    comparisons = list(zip(scores, other, strict=True))
    effects = {
        "proposal_changed": candidate != proposal,
        "eligibility_changed": any(a["allowed"] != b["allowed"]
                                   for a, b in comparisons),
        "score_changed": any(a["allowed"] and b["allowed"] and a["score"] != b["score"]
                             for a, b in comparisons),
        "action_changed": actual.last[0] != masked.last[0],
    }
    rounds.need(positive or not any(effects.values()))
    for key, changed in effects.items():
        count[key] += int(changed)
    return actual, dict(readings=trace, flipped=flipped, summary=summary)


def _report(waves):
    total = sum(waves, Counter())
    return dict(
        streams=total["streams"],
        previous={key: total["prev_" + key] for key in CHANNEL},
        prior_hold_eligible=total["prior_hold_eligible"],
        positive={key: total["positive_" + key] for key in CHANNEL.values()},
        proposal_changed=total["proposal_changed"],
        eligibility_changed=total["eligibility_changed"],
        score_changed=total["score_changed"],
        action_changed=total["action_changed"],
        pairs=total["pairs"], discordant=total["discordant"], flipped=total["flipped"],
        proposal_flips=total["proposal_flips"], check_flips=total["check_flips"],
        writer_rows=total["writer_rows"],
        writer_example_waves=sum(w["writer_rows"] > 0 for w in waves),
        writer_prompts=total["prompts"],
        writer_positive_rows=total["writer_positive_rows"],
        writer_positive_prompts=total["writer_positive_prompts"],
        writer_positive_waves=sum(w["writer_positive_prompts"] > 0 for w in waves),
        by_wave={name: [w[name] for w in waves] for name in (
            "now_adopt", "now_hold", "now_revert", "positive_e", "positive_f",
            "positive_w", "score_changed", "writer_positive_prompts", "flipped",
        )},
    )


def audit():
    """Verify the public records and return counts per arm, never individual rows."""
    paths = json.loads((rounds.HERE / "programs.json").read_bytes())
    events = iter((rounds.HERE / "exposures.jsonl").read_bytes().splitlines())
    history = rounds.history()
    keys = [(line, arm) for line in range(3) for arm in rounds.ARMS]
    rounds.need([(p["line"], p["arm"]) for p in paths] == keys)
    states = {key: [rounds.Versions() for _ in range(8)] for key in keys}
    counts = {arm: [Counter() for _ in history] for arm in rounds.ARMS}
    for g, wave in enumerate(history, 1):
        for path in paths:
            line, arm = path["line"], path["arm"]
            versions = path["programs"]
            rounds.need(len(versions) == 5 and len(path["status"]) == 4)
            rounds.need(versions[0] == rounds.G0.export())
            if path["status"][g - 1] != "valid":
                rounds.need(versions[g] == versions[g - 1])
            program = rounds.Program(versions[g - 1])
            count = counts[arm][g - 1]
            stream_states = states[line, arm]
            exposures = []
            for stream, rows in enumerate(wave):
                seed = 410000 + 1000 * line + 10 * g + stream
                actual, item = _audit_step(count, program, stream_states[stream],
                                           rows, seed, arm == "shuffled")
                stream_states[stream] = actual
                exposures.append(item)
            # A prompt sees rounded rows. Blind has a rollout but no examples.
            shown = [] if arm == "blind" else [x["summary"] for x in exposures]
            body = writer.prompt(program, shown)
            event = dict(case=f"step-{g}-{line}-{arm}", exposures=exposures,
                         request=rounds.sha(body.encode()))
            recorded = json.loads(next(events, b"null"))
            rounds.need(rounds.pack(event) == rounds.pack(recorded))
            count["prompts"] += 1
            count["writer_rows"] += len(shown)
            shown_positive = sum(any(r[3]) for r in shown)
            count["writer_positive_rows"] += shown_positive
            count["writer_positive_prompts"] += int(shown_positive > 0)
    rounds.need(next(events, None) is None)
    return {arm: _report(waves) for arm, waves in counts.items()}


if __name__ == "__main__":
    print(rounds.pack(audit()).decode())
