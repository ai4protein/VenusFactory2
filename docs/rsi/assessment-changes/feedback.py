"""A writer sees the latest graded wave and brief, unmodified summaries of its own past."""
from dataclasses import dataclass

import editions as e
from editions import need, pack, sha
import schedule
from agent.scientist.evidence_lab import audit_policy as p
from agent.scientist.evidence_lab import forecast_review as q
from agent.scientist.evidence_lab import dated_review as d
from access_writer import REFERENCE, Grades, products, current


@dataclass(frozen=True, slots=True)
class Presentation:
    common: tuple
    own: tuple
    cold: int
    adapted: int

    def record(self):
        return [[item.export() for item in series] for series in (self.common, self.own)] + [
            self.cold, self.adapted,
        ]


def task(ep):
    return d.Trial(tuple(zip(ep.cases[:4],ep.known,strict=True)),ep.cases[4])


def offer(edits, *, teaching):
    """Align the latest slot with the target. No later version reviews an earlier offer."""
    need(type(edits) is tuple and type(teaching) is bool)
    need(1 <= len(edits) <= (4 if teaching else 5))
    need(all(value is None or type(value) is p.Rule for value in edits))
    first, available = (REFERENCE, edits) if teaching else (edits[0] or REFERENCE, edits[1:])
    return first, *((None,)*(4-len(available))), *available


def trace(episode, revisions):
    subject = task(episode)
    rule = current(revisions)
    return Presentation(
        d.advise(rule, episode.path),
        d.succession(subject,offer(revisions,teaching=True)),
        q.forecast(rule,(),subject.target), q.forecast(rule,subject.observations,subject.target),
    )


def information(fitted):
    bins = []
    for value in range(6):
        labels = [y for x,y in fitted if x.position == value]
        bins.append([sum(labels),len(labels)])
    return dict(count=len(fitted),changes=sum(y for _,y in fitted),initial=bins)


def permute(block, g, truth):
    count = len(truth)
    shift = 1 + int(e.key("rotation",block,g),16) % (count-1)
    return truth[shift:]+truth[:shift]


def summarize(rule, trials, actions, truth):
    """Pair labels with already frozen decisions. Score the one terminal choice only."""
    n = len(trials)
    need(n == len(actions) == len(truth) >= schedule.SAMPLES)
    need(all(e.integer(v,0,1) for v in truth))
    stats = Grades(),Grades()
    cases, raw, corrected, losses = [],[],[],[]
    for index,(ep,activity,y) in enumerate(zip(trials,actions,truth,strict=True)):
        trial = task(ep)
        raw.append((trial.target.signals(),1000*y-activity.cold))
        features = q.correction_inputs(rule,trial.observations,trial.target)
        corrected.append((features,1000*y-activity.adapted))
        candidates = []
        for side,branch in enumerate((activity.common,activity.own)):
            last = branch[-1]
            need(len(last.predictions) == 1)
            for j,view in stats[side].note(last,(y,)).items():
                score = -rule.select.score(view)
                tie = e.key("example",index,side,j)
                sample = [side,last.choice,j,[view[k] for k in p.CREDIT]]
                candidates.append((score,tie,[index,side,j],sample))
        cases.append(min(candidates))
        menu,which = ep.comparison()
        values = [s[-1] for s in ep.values] + [activity.cold,activity.adapted,
                  activity.own[-1].predictions[0],menu[0],menu[1],menu[2] or menu[0],menu[which]]
        losses.append([(value-1000*y)**2 for value in values])
    chosen = sorted(cases)[:schedule.SAMPLES]
    result = dict(count=n,positives=sum(truth),examples=[v[3] for v in chosen],
                  common=stats[0].summary(),own=stats[1].summary(),
                  losses=[e.averaged(sum(col),n) for col in zip(*losses,strict=True)],
                  rank=products(raw,p.FEATURE,1000),probe=products(corrected,p.PROBE,1000))
    return result,[v[2] for v in chosen]


def compress(report):
    """Keep aggregate losses and counts from each earlier report exactly once."""
    result = {k:report[k] for k in ("count","positives","losses")}
    for name in ("common","own"):
        result[name] = {k:report[name][k] for k in ("counts","loss","regret")}
    return result


def make(opening, fit, trial_set, block, arm, program, old):
    g = len(program)+1
    schedule.label(block,arm,g)
    paths,sites,summary = [],[],None
    if g > 1:
        trials, truth = trial_set
        choices = [trace(ep,program) for ep in trials]
        paths = [activity.record() for activity in choices]
        if arm != "withheld":
            paired = permute(block,g,truth) if arm == "displaced" else truth
            summary,sites = summarize(current(program),trials,choices,paired)
    else:
        need(trial_set is None)
    body = dict(reference=REFERENCE.export(),generation=g,fit=fit,report=summary,history=old,
                proposals=[item.export() if item else None for item in program])
    text = opening + "\n" + pack(body).decode("ascii")
    details = dict(path=sha(pack(paths)),locations=sites,report=sha(pack(summary)),history=sha(pack(old)))
    return text,details,summary
