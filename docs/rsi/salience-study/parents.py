"""Fit title-based and descriptor-adjusted parents only on training venues."""
from __future__ import annotations
from collections import Counter
import json
import numpy as np

from census import CACHE, source, require
from records import digest
import split


def inputs(fold, rows):
    require(fold in split.FOLDS and digest(source.encoded(rows)) ==
            source.read(CACHE/"roster.json")[fold]["records"], "unexpected publication order")
    raw = (CACHE/f"{fold}-outcomes.json").read_bytes()
    require(digest(raw) == source.read(CACHE/"routing.json")[fold], "outcomes changed")
    outcomes = json.loads(raw)
    require(len(rows) == len(outcomes) and all(
        len(r["topics"]) == len(y) and all(type(pair) is list and len(pair) == 2
            and all(type(z) is bool for z in pair) and (not pair[1] or pair[0]) for pair in y)
        for r, y in zip(rows, outcomes)), "invalid outcomes")
    return outcomes


def design(rows):
    features, terms, strata, docs, weights = [], [], [], [], []
    for i, row in enumerate(rows):
        count = len(row["topics"])
        for h, words, exact, roots, matched, grams, common, phrase, protein in row["topics"]:
            coverage = exact/words
            stem = matched/max(1,roots)
            overlap = common/max(1,grams)
            features.append([1, np.log(count), np.log(row["words"]+1), np.log(words),
                             coverage, stem, overlap, exact>0, matched>0,
                             coverage == 1, phrase, protein, protein*coverage,
                             coverage*np.log(count), overlap**2])
            terms.append(h)
            strata.append(0 if protein else 1 if exact or matched else 2)
            docs.append(i)
            weights.append(1/count)
    return (np.array(features, dtype=float), terms, np.asarray(strata), np.asarray(docs),
            np.asarray(weights))


def sigmoid(x):
    return 1/(1+np.exp(-np.clip(x,-40.,40.)))


def fit(x, terms, w, target, *, descriptor):
    """Article-weighted logistic regression by block Newton elimination."""
    vocabulary = sorted(set(terms)) if descriptor else []
    lookup = {h: i+1 for i,h in enumerate(vocabulary)}
    codes = np.array([lookup.get(h,0) for h in terms], dtype=int)
    width = len(vocabulary)+1
    beta = np.zeros(x.shape[1])
    extra = np.zeros(width)
    penalty = np.ones(len(beta))
    penalty[0] = 0.
    def totals(values):
        v = np.bincount(codes, weights=values, minlength=width)
        v[0] = 0.
        return v
    for _ in range(50):
        prob = sigmoid(x @ beta + extra[codes])
        errors = w*(target-prob)
        curvature = w*prob*(1-prob)
        g = x.T @ errors - penalty*beta
        H = x.T @ (curvature[:,None]*x) + np.diag(penalty)
        h = totals(errors)-extra
        diagonal = totals(curvature)+1
        cross = np.array([totals(curvature*col) for col in x.T])
        adjust = cross / diagonal
        db = np.linalg.solve(H - adjust @ cross.T, g - adjust @ h)
        de = (h - cross.T @ db)/diagonal
        beta += db
        extra += de
        if max(np.abs(db).max(), np.abs(de).max()) < 1.e-9:
            break
    else:
        raise ArithmeticError("training failed to converge")
    return dict(beta=beta.round(10).tolist(), offsets=dict(zip(vocabulary,extra[1:].round(10).tolist())))


def train(folds):
    rows = folds["train"]
    features, terms, _, _, weights = design(rows)
    data = inputs("train", rows)
    outcome = np.array([value[0] for article in data for value in article], dtype=float)
    return {name:fit(features, terms, weights, outcome, descriptor=flag)
            for name,flag in [("adjusted", True), ("title", False)]}


def predictions(model, x, terms):
    extras = np.array([model["offsets"].get(k,0.) for k in terms])
    return np.rint(sigmoid(x @ np.asarray(model["beta"]) + extras)*100000)/100000


def summarize(p, y, strata, docs, w, articles):
    """Mean over headings within a paper before averaging over papers."""
    u = p*(1-p)
    q = 3*docs+strata
    terms = []
    for values in (2*(y-p)*u, u**2):
        means = np.bincount(q, weights=w*values, minlength=3*articles)
        terms.append(means.reshape(articles,3))
    daily = np.stack(terms, axis=-1).reshape(-1,24,3,2)
    return np.rint(1e9 * np.stack([daily[:,:6].mean(1),daily[:,6:12].mean(1),
              *[daily[:,i:i+2].mean(1) for i in range(12,24,2)]],axis=1)).astype(np.int64)


def panel(rows, data, models, column):
    design_x, terms, group, paper, w = design(rows)
    sizes = Counter(r["journal"] for r in rows)
    require(all(n % split.SIZE == 0 for n in sizes.values()),"mixed journal")
    counts = [n//split.SIZE for n in sizes.values()]
    cursor = 0
    for j,n in sizes.items():
        require(all(r["journal"] == j for r in rows[cursor:cursor+n]),"broken journal run")
        cursor += n
    y = np.asarray([pair[column] for article in data for pair in article],dtype=float)
    values, loss = {}, {}
    for name in ("adjusted","title"):
        p = predictions(models[name],design_x,terms)
        values[name] = summarize(p,y,group,paper,w,len(rows)).tolist()
        daily = np.bincount(paper,weights=w*(p-y)**2,minlength=len(rows))
        periods = daily.reshape(-1,24)[:,12:].reshape(-1,6,2).mean(axis=-1)
        loss[name] = np.rint(1e9*periods).astype(np.int64).tolist()
    return dict(blocks=counts, parents=loss, statistics=values)


def dev_only():
    folds = split.allocation(split.load_inputs())
    require(split.signature(folds) == source.read(CACHE/"roster.json"), "split changed")
    models = train(folds)
    source.save(CACHE/"parents.json",source.encoded(models))
    dev = panel(folds["dev"],inputs("dev",folds["dev"]),models,0)
    source.save(CACHE/"development.json",source.encoded(dev))
    print("development", len(dev["blocks"]),sum(dev["blocks"]),
          digest(source.encoded(dev)), "parents", digest(source.encoded(models)))


if __name__ == "__main__":
    dev_only()
