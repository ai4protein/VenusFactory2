"""Select four completed observations per later target without requests for target outcomes."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

import editions as e
from editions import need
import admission
import allocation
import independent
import intake
import reference


@dataclass(frozen=True, slots=True)
class Boundary:
    pending: frozenset
    later: frozenset
    cutoff: object

    @classmethod
    def authorize(cls, dates, roles):
        """Only for the completed time split, before opening any later XML."""
        allocation.verify_allocation(dates,roles)
        c = max(dates[j][1] for name in e.QUEUE for j in roles[name])
        old = frozenset(roles["pending"])
        new = frozenset(roles["test"])
        need(len(old) == 131 and len(new) == 230 and old.isdisjoint(new))
        need(all(dates[i][0] <= c < dates[i][1] for i in old))
        need(all(dates[i][0] > c for i in new))
        need(old.isdisjoint(roles["unavailable"]) and new.isdisjoint(roles["unavailable"]))
        return cls(old,new,c)

    def initial(self, i, read):
        need(e.integer(i,0,3885) and (i in self.pending or i in self.later))
        value = read(i,1)
        need(type(value) is intake.Point)
        return value

    def prior(self, i, users, dates, read):
        need(e.integer(i,0,3885) and i in self.pending and i not in self.later)
        need(users and set(users) <= self.later)
        need(dates[i][0] <= self.cutoff < dates[i][1])
        need(all(dates[i][1] < dates[j][0] for j in users))
        return read(i,2)


def projector(src, records, dates):
    def read(i, version):
        need(e.integer(i,0,3885) and e.integer(version,1,2))
        doc = records[i][version-1]
        need(doc.version == version)
        raw = intake.safe_jats.bytes_for(src,doc)
        return intake.summarize(raw,doc,dates[i])
    return read


def select(dates, roles, points):
    bank, targets = roles["pending"],roles["test"]
    chosen,users = {},{}
    for i in targets:
        keys = reference.library_keys(i,dates,bank,points,forward=True)
        need(keys == independent.independent_selection(i,dates,bank,points,True))
        need(len({dates[z][1] for z in keys}) == len(keys) == 4)
        need(all(dates[z][1] < dates[i][0] for z in keys))
        chosen[i] = keys
        for j in keys:
            users.setdefault(j,[]).append(i)
    need(set(users) <= set(bank) and set(users).isdisjoint(targets))
    return chosen,users


def project(boundary, dates, roles, reader):
    """Stage one uses initial versions. Stage two reads the selected prior outcomes only."""
    order = roles["pending"] + roles["test"]
    need(len(order) == len(set(order)) and set(order) == boundary.pending | boundary.later)
    forecasts = {i:boundary.initial(i,reader) for i in order}
    selected,users = select(dates,roles,forecasts)
    labels = {}
    for j in roles["pending"]:
        if j in users:
            revised = boundary.prior(j,users[j],dates,reader)
            labels[j] = intake.changed(forecasts[j],revised)
    return dict(
        features=[[i,forecasts[i].position,list(forecasts[i].values)] for i in order],
        library=[[j,y] for j,y in labels.items()],
        support=[[i,list(keys)] for i,keys in selected.items()],
    )


def acquire(dates, roles):
    access = Boundary.authorize(dates,roles)
    with intake.archive() as (source,records):
        return project(access,dates,roles,projector(source,records,dates))


def decode(raw, dates, roles):
    need(type(raw) is dict and set(raw) == {"features","library","support"})
    bank, targets = roles["pending"],roles["test"]
    order = bank+targets
    need([r[0] for r in raw["features"]] == order and len(order) == len(set(order)))
    points,labels = {},{}
    for j,value,row in raw["features"]:
        need(e.integer(j,0,3885) and type(row) is list)
        points[j] = intake.Point(value,tuple(row))
    assignment,users = select(dates,roles,points)
    need(raw["support"] == [[j,list(assignment[j])] for j in targets])
    need([row[0] for row in raw["library"]] == [j for j in bank if j in users])
    for j,y in raw["library"]:
        need(e.integer(j,0,3885) and e.integer(y,0,1) and j not in targets)
        labels[j] = y
    need(set(users) == set(labels) and set(labels).isdisjoint(targets))
    return points,labels,assignment


def build(dates, roles, raw, model):
    points,labels,selected = decode(raw,dates,roles)
    bank = [i for i in roles["pending"] if i in labels]
    episodes = []
    for t,i in enumerate(roles["test"]):
        # Restrict the input mapping itself to observations available before i.
        available = [j for j in bank if dates[j][1] < dates[i][0]]
        x = {j:points[j] for j in (*available,i)}
        past = {j:labels[j] for j in available}
        args = i,t,dates,available,x,past,model
        ep = reference.make(*args,forward=True)
        independent.exercise(*args,ep,forward=True)
        need(ep.support == selected[i])
        episodes.append(ep)
    return tuple(episodes)


def calendar(dates, ids):
    by_month = [(dates[i][0].year,dates[i][0].month) for i in ids]
    levels = sorted(set(by_month))
    return [levels.index(pair) for pair in by_month]


def dependency(dates, roles, trials):
    targets = roles["test"]
    need(len(targets) == len(trials))
    use = Counter(j for item in trials for j in item.support)
    anchor = min(use,key=lambda j:(-use[j],allocation.opaque(j)))
    months = calendar(dates,targets)
    omit = [int(anchor in item.support) for item in trials]
    need(sum(omit) == use[anchor] and sum(use.values()) == len(targets)*4)
    report = dict(support=admission.support(use),excluded=sum(omit),retained=len(targets)-sum(omit),
                  first_months=[months.count(i) for i in range(max(months)+1)],
                  primary=len(targets),dates=len({dates[i][0] for i in targets}),
                  union_first=len(roles["pending"])+len(targets),union_second=len(use),
                  unavailable=len(roles["unavailable"]),target_changes_opened=0)
    return months,omit,report
