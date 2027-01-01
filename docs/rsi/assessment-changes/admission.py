"""Single development admission decision for the dated alert study."""
from collections import Counter
from dataclasses import asdict
import sys

import editions as e
from editions import need
import allocation as split
import intake
import reference
import independent


CATEGORIES = ("install_benefit", "install_harm", "return_benefit", "return_harm")
TRAINING = "development.local"


def parse(rows, roles):
    ids = [i for role in e.QUEUE for i in roles[role]]
    need([r[0] for r in e.labelled(rows, 280)] == ids and len(set(ids)) == 280)
    x, y = {}, {}
    for i, pos, values, outcome in rows:
        need(e.integer(i, 0, 3885) and type(values) is list and e.integer(outcome, 0, 1))
        x[i], y[i] = intake.Point(pos, tuple(values)), outcome
    return x,y


def development_model(roles, x, y):
    rows = tuple((x[i], y[i]) for i in roles["fit"])
    model = reference.estimate(rows)
    independent.regression(rows, model)
    return model


def support(counts):
    return dict(used=len(counts), reads=sum(counts.values()), largest=max(counts.values()),
                twice_or_more=sum(int(v>1) for v in counts.values()),
                sum_squared=sum(n*n for n in counts.values()))


def criteria(levels):
    return {"fitting": min(levels["fit"].values()) >= 16, **{
        name:min(levels[name].values()) >= 6 for name in e.WAVES}}


def directions(waves):
    tests = {}
    for name in CATEGORIES:
        event = [waves[w]["events"][name] for w in e.WAVES]
        tests[name] = dict(total=sum(event), waves=sum(c>0 for c in event))
    return tests


def decide(checks, capacity):
    return (all(checks.values()) and set(capacity) == set(CATEGORIES) and
            all(v["total"] >= 12 and v["waves"] >= 3 for v in capacity.values()))


def opportunity_summary(dates, roles, points, outcomes):
    model = development_model(roles, points, outcomes)
    library = roles["library"]
    past = {k:outcomes[k] for k in library}
    use = Counter()
    results = {}
    for name in e.WAVES:
        counts, usage = Counter(), Counter()
        trials = []
        for n,i in enumerate(roles[name]):
            episode = reference.make(i, n, dates, library, points, past, model, forward=False)
            forecast, action = independent.exercise(i, n, dates, library, points, past,
                                                    model, episode, forward=False)
            facts = reference.opportunities(episode, outcomes[i])
            need(facts == independent.consequences(forecast, action, outcomes[i]))
            trials.append((episode.support, forecast, action, outcomes[i]))
            counts.update(facts)
            usage.update(episode.support)
        need(usage.total() == 4*len(roles[name]))
        use.update(usage)
        results[name] = dict(events=dict(counts), support=support(usage), digest=e.sha(e.pack(trials)))
    return dict(model=e.sha(e.pack(asdict(model))), teaching=results,
                library=support(use), directions=directions(results))


def assess(dates, roles, rows):
    x, y = parse(rows, roles)
    levels = {}
    for name in e.QUEUE:
        n = len(roles[name])
        changed = sum(y[j] for j in roles[name])
        levels[name] = dict(changed=changed, stable=n-changed)
    checks = criteria(levels)
    if min(levels["fit"].values()) == 0:
        results = {"directions": {}, "reason": "constant fitting outcomes"}
    else:
        results = opportunity_summary(dates, roles, x, y)
    eligible = decide(checks, results["directions"])
    return dict(design=e.sha(e.read(e.HERE/"DESIGN.md")), split=split.seal(dates, roles),
                data=e.sha(e.pack(rows)), outcomes=levels, class_support=checks,
                conditions=results, eligible=eligible, future_outcomes=0, writer_requests=0)


def main():
    need(__debug__ and sys.argv[1:] in (["admit"], ["recheck"]))
    sys.addaudithook(e.offline)
    e.verify_dependencies()
    dates, roles = split.allocation()
    target = e.private()/TRAINING
    path = e.private()/"admission.json"
    if sys.argv[1] == "admit":
        need(not target.exists() and not path.exists())
        rows = intake.development()
        digest = e.put(target,e.pack(rows))
        report = assess(dates, roles, e.document(target, digest))
        need(digest == report["data"])
        result = e.put(path,e.pack(report))
    else:
        prior = e.document(path)
        rows = e.document(target,prior["data"])
        need(rows == intake.development())
        report = assess(dates, roles, rows)
        need(report == prior, "different admission statistics")
        result = e.sha(e.pack(prior))
    print("eligible", report["eligible"], "receipt", result)


if __name__ == "__main__":
    main()
