"""Fixed-capacity evaluation. Use only off-line, completed screening decisions."""
from fractions import Fraction
from functools import lru_cache
from itertools import permutations

from agent.scientist.evidence_lab.review_adaptation import Packet, expected, fit, pooled
from corpus import require

ASSIGNMENTS = tuple(permutations(range(4)))
BROKEN = tuple(i for i,order in enumerate(ASSIGNMENTS) if all(a!=b for a,b in enumerate(order)))
ZERO = (0,0,0)
LEAD = (1,0,0)
DENOMINATOR = 16*6*15


def average(values):
    items = list(values)
    return Fraction(sum(items), len(items))


def partitions(packets, fold):
    require(type(fold) is int and 0 <= fold < 4)
    require(type(packets) is tuple and len(packets)==8)
    require(all(type(p) is Packet and p.slots==5 and p.key==i and len(p.strata)==12
                for i,p in enumerate(packets)))
    test = packets[2*fold:2*fold+2]
    train = packets[:2*fold] + packets[2*fold+2:]
    out = []
    for i in range(6):
        order = train[i:]+train[:i]
        past, h = order[:-1], order[-1]
        require(len({p.key for p in (*past,h,*test)})==8)
        out.append((past,h))
    return tuple(out), tuple(a+b for a,b in zip(test[0].strata, test[1].strata, strict=True))


def scorer(panels):
    # Cache only the numerical comparison at hand and release at fold end.
    @lru_cache(maxsize=4096)
    def score(weights):
        if weights == (ZERO,)*3:
            return sum(Fraction(count, 8)*sum(row[j].gain for p in panels for row in p)
                       for count,j in ((4,1),(2,2),(1,3)))
        return sum(expected(panel, weights) for panel in panels)

    return score


def decompose(score, first, last, order):
    current = [first]*3
    baseline = score(tuple(current))
    previous = baseline
    parts = [None]*3
    for index in order:
        current[index] = last
        level = score(tuple(current))
        parts[index] = level - previous
        previous = level
    require(sum(parts) == score((last,)*3)-baseline)
    return parts


def series(past, h, score):
    points = []
    start = None
    for g in range(1,6):
        current = past[:g]
        rule = fit(current)
        control = rule.unchanged_gain()
        ordinary = pooled(current+(h,))
        blind = fit(current,blind=True).adapt(h)
        aligned = rule.adapt(h)
        active = [score((rule.adapt(h, order),)*3) for order in ASSIGNMENTS]
        fixed = [score((control.adapt(h, order),)*3) for order in ASSIGNMENTS]
        if g==1:
            require(all(rule.adapt(h,p)==control.adapt(h,p) for p in ASSIGNMENTS))
            start = aligned
            require(active==fixed and aligned==pooled((h,)))
        require(score((aligned,)*3)==active[0])
        points.append(dict(full=active, constant=fixed, origin=score((rule.prior,)*3),
                           pooled=score((ordinary,)*3), blind=score((blind,)*3),
                           inner=score((start,)*3), lead=score((LEAD,)*3), uniform=score((ZERO,)*3)))
    forward = decompose(score,start,aligned,(0,1,2))
    backward = decompose(score,start,aligned,(2,1,0))
    return dict(path=points, forward=forward, backward=backward)


def combine(objs):
    """Aggregate structured results exactly, never treating rotations as new test blocks."""
    item = objs[0]
    if isinstance(item,dict):
        require(all(obj.keys()==item.keys() for obj in objs))
        return {k:combine([obj[k] for obj in objs]) for k in item}
    if isinstance(item,list):
        return [combine(values) for values in zip(*objs,strict=True)]
    return average(objs)


def evaluate(packets):
    folds = []
    for i in range(4):
        histories, panels = partitions(packets,i)
        score = scorer(panels)
        folds.append(combine([series(past,h,score) for past,h in histories]))
        score.cache_clear()
    return folds


def effects(point, assignments):
    active = point["full"]
    fixed = point["constant"]
    level = active[0]
    advantage = level - average(active[i] for i in assignments)
    fixed_advantage = fixed[0] - average(fixed[i] for i in assignments)
    return dict(level=level, pairing=advantage, adaptation=level-point["origin"],
                change_at_prior=level-fixed[0], pairing_at_prior=advantage-fixed_advantage,
                **{k:level-point[k] for k in ("pooled","inner","blind","lead","uniform")})


def spans(points):
    def gap(key,i,j):
        return points[j][key]-points[i][key]
    return {key:[gap(key,0,2),gap(key,2,4),gap(key,0,4)] for key in ("level","pairing")}


def diagnostic(folds, assignments):
    agg = combine(folds)
    path = [effects(p,assignments) for p in agg["path"]]
    per_fold = [spans([effects(p,assignments) for p in f["path"]]) for f in folds]
    changes = spans(path)
    by_order = [spans([effects(p,(i,)) for p in agg["path"]])["pairing"][2] for i in assignments]
    outcome = path[-1]
    passed = (all(x>0 for gaps in changes.values() for x in gaps[:2]) and
              all(outcome[k]>0 for k in ("pooled","inner","blind","lead","uniform")) and
              all(row[k][2]>0 for row in per_fold for k in ("level","pairing")))
    return dict(points=path, changes=changes, spans_by_fold=per_fold, changes_by_assignment=by_order,
                forward=agg["forward"], backward=agg["backward"], passed=passed)


def summarize(layouts):
    out = {}
    for key, folds in layouts.items():
        require(len(folds)==4)
        out[key] = {"all":diagnostic(folds, range(24)), "broken":diagnostic(folds, BROKEN)}
    main = out["hash"]["all"]
    swap = out["hash_reverse"]["all"]["changes"]
    last = main["points"][-1]
    ok = (main["passed"] and last["pairing_at_prior"]>0 and last["change_at_prior"]>0
          and swap["pairing"][2]>0 and swap["level"][2]>0)
    return dict(layouts=out, signal=ok)
