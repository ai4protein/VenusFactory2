"""First-stage support checks. No model or future cohort access."""
from collections import Counter
import json
import sys
import traceback

from access import ROOT, log, need, pack, sha
from intake import frame, groups, journals, tag

FILES = ("PILOT.md","access.py","intake.py","pilot.py")
YEARS = (2008,2009,2010)


def errors(row):
    # Probabilities in twentieths: 5/20 and (k+1)/5. Loss in 1200ths per paper.
    base, alt = 5, 4*(row[0]+1)
    def loss(p,hits):
        return hits*(20-p)**2 + (3-hits)*p**2
    return [[loss(base,k),loss(alt,k)] for k in row[1:]]


def shifts(rows, label):
    n = len(rows)
    need(n >= 2)
    order = sorted(range(n), key=lambda i:tag(label,str(i)))
    return [order[(order.index(i)+1) % n] for i in range(n)]


def evidence(rows):
    return [[x-y for x,y in errors(r)] for r in rows]


def support(rows, roots):
    need(len(roots) == len(rows))
    n = len(rows)
    if n < 2:
        return dict(advance=False, n=n)
    gaps = evidence(rows)
    need(all(x for case in gaps for x in case))
    move = shifts(rows, "pilot-rotation-v1")
    counts = [[sum((t>0) == i and (z>0) == j for _,t,z in gaps) for j in (0,1)] for i in (0,1)]
    changes = [sum((gaps[i][k]>0) != (gaps[j][k]>0) for i,j in enumerate(move)) for k in (1,2)]
    affected = sum(gaps[i][1:] != gaps[j][1:] for i,j in enumerate(move))
    sizes = Counter(roots)
    checks = dict(complete=n>=60, components=len(sizes)>=45, concentration=max(sizes.values())*5<=n,
                  all_transitions=min(map(min,counts))>=8, displaced=4*affected>=3*n,
                  signs=4*min(changes)>=n)
    return dict(n=n, components=len(sizes), largest=max(sizes.values()), transitions=counts,
                sign_changes=changes, displaced=affected, checks=checks, advance=all(checks.values()),
                hit_sums=[sum(r[k] for r in rows) for k in range(4)],
                brier_sums=[[sum(errors(r)[w][p] for r in rows) for p in (0,1)] for w in range(3)])


def pin():
    return sha(pack({f:sha((ROOT/f).read_bytes()) for f in FILES}))


def main(commitment):
    need(pin() == commitment)
    with (ROOT/"pilot_reconciled.lock").open("xb") as f:
        f.write(pack(dict(pin=commitment)))
    log("lock", pin=commitment)
    raw, initial = frame(YEARS,"reconciled-first")
    pool, population = journals(raw)
    repeated = frame(YEARS,"reconciled-second")[1]
    need(initial == repeated and pin() == commitment)
    rows = [c[0] for _,c in pool]
    group = groups([c[1] for _,c in pool])
    results = support(rows,group)
    record = dict(lock=commitment, frame=initial, population=population, rows=rows, groups=group, results=results)
    blob = pack(record)
    with (ROOT/"pilot.json").open("xb") as f:
        f.write(blob)
    log("sealed", digest=sha(blob))
    print("pilot", sha(blob), population, results)


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except BaseException as exc:
        frames = [row.lineno for row in traceback.extract_tb(exc.__traceback__)]
        log("error", kind=type(exc).__name__, lines=frames)
        print(type(exc).__name__, frames)
        raise SystemExit(1) from None
