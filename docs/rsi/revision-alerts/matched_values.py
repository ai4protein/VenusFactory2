"""Generate report tables from teaching waves. This module has no file access."""
from study_runtime import feedback, CODE
from agent.scientist.evidence_lab import forecast_feedback as match
from pathlib import Path

from source import require, encoded, sha
import routing


require(Path(match.__file__).resolve().parent == CODE)


def compare(episodes, program):
    effective = tuple(feedback.current(program[:i]) for i in range(1, len(program)+1))
    return tuple(match.replay(feedback.task(ep), ep.path, effective) for ep in episodes)


def prepare(opening, fit, wave, block, arm, program, old):
    g = len(program)+1
    routing.label(block, arm, g)
    path, replays, sites = [], [], []
    report = changes = None
    if g == 1:
        require(wave is None and not old)
    else:
        trials, truth = wave
        activity = [feedback.trace(ep, program) for ep in trials]
        path = [row.record() for row in activity]
        same = compare(trials, program)
        for row, trail in zip(same, activity, strict=True):
            draft = row.drafts[-1]
            require((draft.cold, draft.adapted, draft.choose) ==
                    (trail.cold, trail.adapted, trail.common[-1].choice))
        replays = [row.export() for row in same]
        if arm != "withheld":
            labels = feedback.permute(block, g, truth) if arm == "displaced" else truth
            report, sites = feedback.summarize(feedback.current(program), trials, activity, labels)
            score = match.summarize(same, labels)
            latest = score["scores"][-1]
            require(latest[:2] == report["losses"][5:7])
            require((latest[5], latest[7]) == (report["common"]["loss"], report["common"]["regret"]))
            if arm in ("matched", "displaced"):
                changes = score
    body = dict(reference=feedback.REFERENCE.export(), generation=g, fit=fit, report=report, history=old,
                proposals=[x.export() if x else None for x in program], comparison=changes)
    text = opening + "\n" + encoded(body).decode("ascii")
    proof = {k: sha(encoded(v)) for k, v in dict(path=path, replay=replays, report=report,
                                                history=old, comparison=changes).items()}
    proof["locations"] = sites
    return text, proof, report
