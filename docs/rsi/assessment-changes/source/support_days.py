"""Date-only roles with no access to assessment values."""
from collections import Counter
from datetime import date
from bisect import bisect_left

from date_capacity import plan, confirm


def partition(timings):
    starts = {i:item[0] for i,item in timings.items()}
    ends = {i:item[1] for i,item in timings.items()}
    assert all(type(v) is date for v in (*starts.values(), *ends.values()))
    days = sorted(ends.values())
    cuts = [days[i-1] for i in (80,120,160,200,240,280)]
    assert len(set(cuts)) == 6
    dev = [[] for _ in cuts]
    library, test = [], []
    for i,(first,last) in sorted(timings.items()):
        assert first < last
        if first > cuts[-1]:
            test.append(i)
        elif last > cuts[-1]:
            library.append(i)
        else:
            dev[bisect_left(cuts,last)].append(i)
    assert {i for group in (*dev,library,test) for i in group}==set(timings)
    assert sum(map(len,dev))+len(library)+len(test)==len(timings)
    return tuple(map(tuple,dev)),tuple(library),tuple(test)


def diagnose(timings):
    pairs = list(timings.values())
    earlier = plan(pairs)
    confirm(pairs,earlier)
    dev, bank, future = partition(timings)
    first, end = zip(*pairs)
    median = sorted(end)[79]
    assert set(dev[0])=={i for i,(_,t) in timings.items() if t<=median}
    completed = sorted(end)[279]
    assert set(future)=={i for i,(v,_) in timings.items() if v>completed}
    assert set(bank)=={i for i,(v,t) in timings.items() if v<=completed<t}
    assert [len(t) for t in dev[2:]]==[s["count"] for s in earlier["cuts"][1:]]
    assert len(dev[0])+len(dev[1])==earlier["cuts"][0]["complete"]
    assert all(max(timings[i][1] for i in dev[k])<min(timings[i][1] for i in dev[k+1]) for k in range(5))
    after = sorted(timings[i][1] for i in bank)
    unique = sorted(set(after))
    available = {i:(bisect_left(after,timings[i][0]),bisect_left(unique,timings[i][0])) for i in future}
    for i in future:
        supporting=[t for d,t in pairs if d<=completed<t<timings[i][0]]
        assert available[i]==(len(supporting),len(set(supporting)))
    counts=[]
    for k in (4,8,16):
        selected=[i for i in future if available[i][1]>=k]
        dates=Counter(timings[i][0] for i in selected)
        counts.append(dict(required=k,any_days=sum(t>=k for t,_ in available.values()),
                           separate_days=len(selected),starts=len(dates),
                           months=len({(d.year,d.month) for d in dates}),
                           largest_start=max(dates.values(),default=0)))
    distinct=len({timings[i][1] for i in dev[1]})
    target=counts[0]
    good=(len(dev[0])>=64 and len(dev[1])>=32 and distinct>=16
          and min(map(len,dev[2:]))>=32 and target["separate_days"]>=160
          and target["starts"]>=100 and target["months"]>=12)
    return dict(development=list(map(len,dev)),development_library_days=distinct,
                pending=len(bank),future=len(future),pending_days=len(unique),
                eligible=counts,capacity=good)
