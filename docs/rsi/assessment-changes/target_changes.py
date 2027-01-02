"""Compute the binary outcomes only for a signed-off set of 230 terminal forecasts."""
import sys

import editions as e
from editions import need,pack
import evaluation_gate as gate
import observation_set as observed
import intake


def targets(dates, roles, initial, read):
    boundary = observed.Boundary.authorize(dates,roles)
    points,_,_ = observed.decode(initial,dates,roles)
    order = roles["test"]
    need(len(order) == len(set(order)) == len(boundary.later) == 230)
    need(set(order) == boundary.later and set(order).isdisjoint(roles["unavailable"]))
    need(all(dates[i][0] > boundary.cutoff for i in order))
    seen = []
    for i in order:
        later = read(i,2)
        y = intake.changed(points[i],later)
        need(y == int(points[i].values[0] != 400*later-1000))
        seen.append(y)
    return seen


def outcome_details(key,values):
    need(type(values) is list and len(values) == 230 and all(e.integer(y,0,1) for y in values))
    return dict(replay=key,manuscripts=len(values),changed=sum(values),
                stable=values.count(0),ordered=e.sha(pack(values)))


def verified(key):
    """Refuse to open any terminal XML before rechecking the sealed numerical file."""
    signed = gate.certified(key)
    token = signed["observations"]
    rows,dates,roles,trials,_,_ = gate.released(token)
    initial,storage,_ = gate.files()
    gate.ledger.replay(storage,trials,rows,signed["projection"])
    data = e.document(initial,e.document(gate.INPUT,token)["data"])
    return dates,roles,data


def obtain(token):
    dates,roles,initial = verified(token)
    with intake.archive() as (src,records):
        return targets(dates,roles,initial,observed.projector(src,records,dates))


def run(args):
    need(__debug__ and len(args) == 2 and args[0] in ("--record","--check"))
    sys.addaudithook(e.offline)
    token = gate.plan.schedule.digest(args[1])
    new = args[0] == "--record"
    if new:
        gate.ensure_closed(4)
    else:
        need(e.document(gate.REVEALED)["replay"] == token)
    flags = obtain(token)
    summary = outcome_details(token,flags)
    need(gate.plan.save(gate.files()[-1],flags,new) == summary["ordered"])
    print("outcomes",gate.plan.save(gate.REVEALED,summary,new))


if __name__ == "__main__":
    run(sys.argv[1:])
