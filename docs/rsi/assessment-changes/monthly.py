"""Aggregate exact paired statistics by writing history and initial publication month."""
from collections import Counter
import csv
import io
import re

import editions as e
from editions import need
import terminal_cost as cost
import verify_cost


MONTHS = 22
FEWER = "reduced"
WRITERS = 12
CONDITIONS = ("paired","displaced","withheld","swapped")
FIELDS = ("month","history",*cost.FIELDS)


def item(block,arm,g):
    need(e.integer(block,0,11) and arm in CONDITIONS and e.integer(g,1,5))
    if g == 1:
        arm = "shared"
    elif arm == "swapped" and g < 4:
        arm = "paired"
    return f"edition33-{block:02}-{arm}-{g}"


def histories():
    ids = {item(b,k,g) for b in range(WRITERS) for k in CONDITIONS for g in range(1,6)}
    need(len(ids) == 180)
    return ("fixed",*sorted(ids))


def fields(name):
    if name == "fixed":
        return ("n",*cost.FIXED,*cost.COMMON)
    extra = cost.CROSSED if name.endswith("-paired-5") else ()
    return ("n",*cost.SCORE,*extra,*cost.REVIEW)


def blank():
    return {key:dict.fromkeys(fields(key),0) for key in histories()}


def add(table,values):
    need(table.keys() == values.keys())
    for method,entry in values.items():
        previous = table[method]
        need(previous.keys() == entry.keys())
        for name,v in entry.items():
            previous[name] += v


def total(series):
    result = blank()
    for part in series:
        add(result,part)
    verify_cost.totals(result)
    return result


def aggregate(rows,labels,months,exclude):
    need(len(labels) == len(months) == len(exclude))
    need(all(e.integer(y,0,1) for y in labels) and all(e.integer(i,0,1) for i in exclude))
    need(all(e.integer(m,0,MONTHS-1) for m in months) and set(months) == set(range(MONTHS)))
    entries = {str(i):blank() for i in range(MONTHS)}
    entries[FEWER] = blank()
    for i,(raw,label,month,skip) in enumerate(zip(rows,labels,months,exclude,strict=True)):
        need(raw["index"] == i)
        values = cost.frame(raw,label)
        verify_cost.confirm(raw,label,values)
        add(entries[str(month)],values)
        if not skip:
            add(entries[FEWER],values)
    for section in entries.values():
        verify_cost.totals(section)
    freq = Counter(months)
    need([entries[str(i)]["fixed"]["n"] for i in range(MONTHS)] == [freq[i] for i in range(MONTHS)])
    need(entries[FEWER]["fixed"]["n"] == len(labels)-sum(exclude))
    return entries


def export(entries):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output,fieldnames=FIELDS,lineterminator="\n")
    writer.writeheader()
    need(list(entries) == [*map(str,range(MONTHS)),FEWER])
    for period,table in entries.items():
        need(tuple(table) == histories())
        for name,values in table.items():
            need(set(values) == set(fields(name)))
            writer.writerow(dict(month=period,history=name,**values))
    return output.getvalue().encode("ascii")


def parse(raw):
    want = histories()
    reader = csv.DictReader(io.StringIO(raw.decode("ascii"),newline=""))
    need(tuple(reader.fieldnames) == FIELDS)
    data = {}
    grid = ((month,k) for month in [*map(str,range(MONTHS)),FEWER] for k in want)
    for (month,case),source in zip(grid,reader,strict=True):
        need((month,case) == (source.pop("month"),source.pop("history")))
        fields_here = fields(case)
        numbers = {k:v for k,v in source.items() if v}
        need(set(numbers) == set(fields_here))
        need(all(re.fullmatch("-?[0-9]{1,10}",x) for x in numbers.values()))
        values = {name:int(numbers[name]) for name in fields_here}
        need(0 <= values["n"] <= 230)
        for label,v in values.items():
            need(-(980100 if label=="A" else 0)*values["n"] <= v <= 980100*values["n"])
        data.setdefault(month,{})[case] = values
    need(export(data) == raw)
    for span in data.values():
        verify_cost.totals(span)
    return data


def validate(data,design):
    need(set(data) == {*map(str,range(MONTHS)),FEWER})
    sizes = [data[str(i)]["fixed"]["n"] for i in range(MONTHS)]
    need(len(sizes) == MONTHS and min(sizes) >= 1 and sum(sizes) == 230)
    need(design["primary"] == 230 and sizes == design["first_months"])
    m = data[FEWER]["fixed"]["n"]
    need(design["retained"] == m == 230-design["excluded"])
    return sizes
