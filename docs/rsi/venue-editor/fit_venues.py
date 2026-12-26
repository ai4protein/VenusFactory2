"""Fit new parents on training journals and check development support."""
import json

import numpy as np

from partition import load_folds, frozen
from enroll import records, source, PRIVATE, HERE, require
import parents
import support
import check_panel
import check_support


def labels(fold, rows, directory=PRIVATE, *, assessment=False):
    require(fold in (("one","two") if assessment else ("train","dev")), "wrong study phase")
    bound = source.read(directory/"roster.json")[fold]
    require(bound["records"]==records.digest(source.encoded(rows)), "publication order")
    raw = (directory/f"{fold}-outcomes.json").read_bytes()
    require(source.read(directory/"routing.json")[fold]==records.digest(raw), "outcome order")
    values = json.loads(raw)
    require(len(rows)==len(values) and all(
        len(r["topics"])==len(y) and all(
            type(v) is list and len(v)==2 and all(type(t) is bool for t in v)
            and (not v[1] or v[0]) for v in y)
        for r,y in zip(rows,values)), "invalid projection")
    return values


def fit(rows, y):
    x,terms,_,_,weights = parents.design(rows)
    outcome = np.asarray([pair[0] for paper in y for pair in paper],dtype=float)
    return {name:parents.fit(x, terms, weights, outcome, descriptor=name=="adjusted")
            for name in support.PARENTS}


def build(rows, y, models, column=0):
    panel = parents.panel(rows,y,models,column)
    # Preserve two complementary six-article budgets, each split into 3+3.
    x,terms,strata,paper,w = parents.design(rows)
    target = np.asarray([z[column] for item in y for z in item],dtype=float)
    panel["quarters"] = {}
    for name in support.PARENTS:
        p = parents.predictions(models[name],x,terms)
        u = p*(1-p)
        a = np.stack([np.bincount(3*paper+strata,weights=w*v,minlength=3*len(rows))
                      for v in (2*(target-p)*u,u**2)],axis=-1).reshape(-1,24,3,2)
        q = a[:,:12].reshape(-1,4,3,3,2).mean(axis=2)
        panel["quarters"][name] = np.rint(1e9*q).astype(np.int64).tolist()
    return panel


def development():
    frozen()
    groups,roster = load_folds()
    require(source.read(HERE/"roster.json")==roster and
            source.read(PRIVATE/"routing.json")==source.read(HERE/"routing.json"),"routing changed")
    train = groups["train"]
    y = labels("train",train)
    models = fit(train,y)
    fit_check = check_panel.verify_fit(train,y,models)
    raw = source.encoded(models)
    source.save(PRIVATE/"parents.json",raw)
    rows = groups["dev"]
    truth = labels("dev",rows)
    panel = build(rows,truth,models)
    source.save(PRIVATE/"development.json",source.encoded(panel))
    panel_check = check_panel.verify(rows,truth,models,0,panel)
    report = support.summarize(panel)
    source.save(PRIVATE/"support.json",source.encoded(report))
    result = check_support.verify(panel,report)
    checks = dict(fit=fit_check,models=records.digest(raw),coefficients=panel_check,support=result,
                  development=records.digest(source.encoded(panel)),summary=records.digest(source.encoded(report)))
    source.save(PRIVATE/"verification.json",source.encoded(checks))
    print(json.dumps(checks,sort_keys=True))
    for name,stats in report["by_parent"].items():
        q = stats["reports"]["quarter"]
        print(name,stats["brier"], {act:q[act] for act in "RWA"})
    if not result["adequate"]:
        raise SystemExit("Insufficient development coverage. Keep both assessments closed.")


if __name__=="__main__":
    development()
