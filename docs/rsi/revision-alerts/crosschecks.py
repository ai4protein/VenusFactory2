"""Second implementation of matched effects. Only numerical values enter here."""
from collections import Counter

from study_runtime import edition_oracle as oracle
from source import require, sha, encoded
import access_oracle as v


def calibration(fitting):
    table = Counter((x.position, y) for x, y in fitting)
    bins = [[table[i, 1], table[i, 0]+table[i, 1]] for i in range(6)]
    return dict(count=len(fitting), changes=sum(row[0] for row in bins), initial=bins)


def reproduce(episodes, edits):
    tree = []
    for i, episode in enumerate(episodes):
        versions = []
        prior = v.ZERO
        rows = oracle.view(episode.cases)
        options = None
        for revision in edits:
            if revision is not None:
                prior = revision
            before, after = oracle.predict(rows, episode.known, prior)[:2]
            choices = []
            for auth in ("active", "forget"):
                sequence = v.journey(episode.known, episode.values, [prior], authority=auth, rotation=i%4)
                last = sequence[-1][0]
                terminal = [prob[0] if prob else None for prob in last[4]]
                require(options is None or options == terminal)
                options = terminal
                choices.append(last[3])
            versions.append([before[-1], after[-1], *choices])
        tree.append([options, versions])
    return tree


def evaluate(tree, truth, block, stage, shifted):
    n = len(tree)
    delta = 1 + int(oracle.digest("rotation", block, stage), 16) % (n-1) if shifted else 0
    columns = [[] for _ in range(stage-1)]
    for index, (values, decisions) in enumerate(tree):
        observed = truth[(index+delta) % n]
        y = observed * 1000
        penalties = {i: (p-y)**2 for i, p in enumerate(values) if p is not None}
        best = min(penalties.values())
        for series, (c, a, i, j) in zip(columns, decisions, strict=True):
            gap = (c-y)**2 - (a-y)**2
            size = (a-c)**2
            row = [(c-y)**2, (a-y)**2, gap, gap+size, size,
                   penalties[i], penalties[j], penalties[i]-best]
            wrong = [0]*4
            if i == 0:
                for k in (1, 2):
                    if k in penalties and penalties[0]-penalties[k] >= 1000:
                        wrong[2*k-1] = penalties[0]-penalties[k]
            elif penalties[i] >= penalties[0]+1000:
                wrong[2*i-2] = penalties[i]-penalties[0]
            series.append((i, wrong, row))

    def transition(old, new):
        totals, jumps, absent, added, savings = Counter(), Counter(), Counter(), Counter(), Counter()
        for (a, x, u), (b, z, w) in zip(old, new, strict=True):
            totals[a, b] += 1
            jumps[a, b] += u[5]-w[5]
            for i in range(4):
                added[i] += z[i] > 0 and x[i] == 0
                absent[i] += x[i] > 0 and z[i] == 0
                savings[i] += x[i]-z[i]
        return dict(moves=[[totals[i, j], v.nearest(jumps[i, j], n)] for i in range(3) for j in range(3)],
                    errors=[[absent[i], added[i], v.nearest(savings[i], n)] for i in range(4)])

    scores = [[oracle.mean(list(vs)) for vs in zip(*(r[2] for r in series), strict=True)]
              for series in columns]
    return dict(scores=scores, first=transition(columns[0], columns[-1]),
                previous=transition(columns[-2] if stage > 2 else columns[0], columns[-1]))


def confirm(text, audit, start, fit, block, arm, edits, old, trials):
    for item in edits:
        if item is not None:
            v.canonical(item)
    report, path, addresses = oracle.replay(block, arm, edits, trials)
    tree = reproduce(trials[0], edits) if edits else []
    comparison = None
    if arm in ("matched", "displaced"):
        comparison = evaluate(tree, trials[1], block, len(edits)+1, arm == "displaced")
    answer = dict(report=report, comparison=comparison, reference=v.ZERO, fit=fit, history=old,
                  generation=len(edits)+1, proposals=edits)
    require(text == start+"\n"+encoded(answer).decode(), "different reconstructed message")
    equivalent = dict(path=path, replay=tree, report=report, comparison=comparison, history=old)
    check = dict(locations=addresses, **{k: sha(encoded(x)) for k, x in equivalent.items()})
    require(audit == check, "diverging decisions or replayed examples")
    return report
