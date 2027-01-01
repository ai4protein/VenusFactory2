"""Check the ordering of two dates per manuscript without using study outcomes."""
from collections import Counter
from bisect import bisect_right
from datetime import date


CUTS = (120, 160, 200, 240, 280)


def plan(rows):
    n = len(rows)
    assert n >= max(CUTS) and all(type(a) is date and type(b) is date and a < b for a,b in rows)
    first = sorted(a for a,_ in rows)
    second = sorted(b for _,b in rows)
    lags = sorted((b-a).days for a,b in rows)
    def counts(days):
        c = Counter(days)
        return dict(unique=len(c), tied_days=sum(n>1 for n in c.values()),
                    on_tied_days=sum(n for n in c.values() if n>1), maximum=max(c.values()),
                    years=dict(sorted(Counter(day.year for day in days).items())))
    def parts(d):
        finished = bisect_right(second, d)
        start = n - bisect_right(first, d)
        pending = n-finished-start
        assert pending == sum(a <= d < b for a,b in rows)
        later = [(a,b) for a,b in rows if a>d]
        assert len(later) == start
        return dict(complete=finished, outstanding=pending, later_starts=start, later_completions=n-finished,
                    unique_start=len({a for a,_ in later}), unique_end=len({b for _,b in later}))
    def balance(d):
        return min(bisect_right(second,d),n-bisect_right(first,d))
    best = max(sorted(set(second)),key=balance)
    cuts=[]
    prev=0
    for need in CUTS:
        d=second[need-1]
        result=parts(d)
        assert result["complete"]>=need
        cuts.append(dict(requested=need, count=result["complete"]-prev, **result))
        prev=result["complete"]
    chosen=parts(best)
    assert balance(best)==min(chosen["complete"],chosen["later_starts"])
    return dict(n=n,first=counts(first),second=counts(second),cuts=cuts,best=chosen,
                lag_days=[lags[(n*i+3)//4-1] for i in (1,2,3)])


def confirm(rows, computed):
    from math import ceil
    n = len(rows)
    assert computed["n"] == n
    data = sorted(set(b for a,b in rows))
    choices = []
    for when in data:
        old = {i for i,(_,b) in enumerate(rows) if b<=when}
        new = {i for i,(a,_) in enumerate(rows) if a>when}
        assert old.isdisjoint(new)
        outstanding = set(range(n))-old-new
        sizes = {"complete":len(old),"outstanding":len(outstanding),"later_starts":len(new),
                 "later_completions":len(new|outstanding),"unique_start":len({rows[j][0]for j in new}),
                 "unique_end":len({rows[j][1]for j in new})}
        choices.append(sizes)
    assert computed["best"] == max(choices,key=lambda x:min(x["complete"],x["later_starts"]))
    previous=0
    for i,k in enumerate((120,160,200,240,280)):
        x=next(t for t in choices if t["complete"]>=k)
        assert computed["cuts"][i] == {**x,"count":x["complete"]-previous,"requested":k}
        previous=x["complete"]
    days=sorted(b.toordinal()-a.toordinal() for a,b in rows)
    assert computed["lag_days"] == [days[ceil(n*q)-1] for q in (.25,.5,.75)]
    for j,field in enumerate(("first","second")):
        dates=[v[j] for v in rows]
        value=[dates.count(d) for d in set(dates)]
        years={d.year for d in dates}
        assert computed[field]==dict(unique=len(value),maximum=max(value),tied_days=len(value)-value.count(1),
                                     on_tied_days=n-value.count(1),
                                     years={y:sum(d.year==y for d in dates) for y in years})
