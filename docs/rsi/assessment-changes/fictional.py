"""Deterministic fictitious dates and assignments. No publisher or model access."""
from datetime import date,timedelta
from random import Random

import editions as e
import allocation
import admission
import observation_set as observed
import schedule
from test_access_oracle import draft
from test_admission import fixture, point


def chronology():
    rows = {}
    first = date(2022,1,1)
    def offset(n):
        return first+timedelta(days=n)
    for j in range(280):
        d = 81 if 79 <= j <= 81 else 200 if 199 <= j <= 200 else 240 if 239 <= j <= 240 else j
        rows[j] = offset(d),offset(d+40)
    for i in range(131):
        rows[i+280] = offset(319),offset(320+i)
    for i in range(9):
        rows[i+411] = offset(320+i%4),offset(380)
    for i in range(230):
        month,day = divmod(i%165,8)
        if month == 20 and day == 4:
            month = 21
        year,m = divmod(month,12)
        start = date(2023+year,1+m,1+day)
        rows[i+420] = start,start+timedelta(days=20)
    roles = allocation.assign(rows)
    allocation.verify_allocation(rows,roles)
    return rows,roles


def synthetic(i, version):
    level = (3*i+i//4)%6
    if version == 1:
        return point(level,(17*i)%2000-1000)
    e.need(version == 2)
    return (level+int(i%7<2))%6


def new_cases():
    dates,roles = chronology()
    boundary = observed.Boundary.authorize(dates,roles)
    submitted = observed.project(boundary,dates,roles,synthetic)
    _,test,records = fixture()
    x,y = admission.parse(records,test)
    fit = admission.development_model(test,x,y)
    episodes = observed.build(dates,roles,submitted,fit)
    return dates,roles,submitted,episodes


def rules(seed=33091):
    rng = Random(seed)
    choices = []
    for g in schedule.ROUNDS:
        for trio in schedule.groups(g):
            for case in trio:
                val = draft(rng).export() if rng.random() < 0.91 else None
                choices.append(dict(case=case,rule=val,status="valid" if val else "invalid_expression"))
    return choices
