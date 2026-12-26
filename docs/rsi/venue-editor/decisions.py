"""Offline trial accounting. Gains are supplied in billionths of Brier loss."""
from __future__ import annotations

import numpy as np

from evolution import s, journals

UNIT = 100000.
NAMES = "RWA"


def judge(programs, gains):
    """Keep the same offer array for all gate counterfactuals."""
    if len(programs)!=len(gains):
        raise ValueError("Path mismatch")
    return np.stack([s.decide(p,g[...,:2],g[...,2:4]) for p,g in zip(programs,gains)])


def value(gains, actions):
    return s.utility(gains,actions)/(4*UNIT)


def components(gains, actions):
    """Return period-specific gains and two-period regret per decision."""
    trial = gains[...,2:4].sum(-1)/(2*UNIT)
    final = gains[...,4:6].sum(-1)/(2*UNIT)
    actual = value(gains,actions)
    best = np.maximum(np.maximum(0,trial),trial+final)/2
    return trial,final,actual,np.maximum(best-actual,0)


def compare(gains, earlier, later):
    """Positive differences denote improvements on exactly the same offers."""
    b,c,v,before = components(gains,earlier)
    _,_,w,after = components(gains,later)
    changes = w-v
    result = dict(gain=changes, corrected_loss=np.maximum(changes,0),
                  introduced_loss=np.maximum(-changes,0), changed=(later!=earlier))
    for i,act in enumerate(NAMES):
        wrong = c<0 if i==2 else c>0
        correct = c>0 if i==2 else c<0
        result["fixed_"+act] = (earlier==i)&wrong&((later==2)==(c>0))
        result["new_"+act] = (later==i)&wrong&((earlier==2)==(c>0))
        result["loss_"+act] = np.where(wrong,np.abs(c)*((earlier==i).astype(float)-(later==i)),0)
        result["lost_correct_"+act] = (earlier==i)&correct&((later==2)!=(c>0))
        for j,dest in enumerate(NAMES):
            result[act+dest] = (earlier==i)&(later==j)
    if not np.allclose(changes,before-after,rtol=1e-12,atol=1e-10):
        raise ArithmeticError("Regret identity")
    return result


def summary(gains, actions, counts):
    """Group the last axis by journal. Additional axes represent paths or offers."""
    def avg(x):
        return float(journals(np.asarray(x,dtype=float),counts).mean())
    b,c,w,loss = components(gains,actions)
    admitted = actions>0
    retained = actions==2
    rolled = actions==1
    forced = admitted*(b+c)/2
    # Chance control conditional on a realized number of withdrawals. Uniform
    # reassignment among trials on each path, including all matched offers.
    axes = tuple(range(1,actions.ndim))
    trials = admitted.sum(axis=axes,keepdims=True)
    fraction = retained.sum(axis=axes,keepdims=True)/np.maximum(1,trials)
    chance = admitted*(b+fraction*c)/2
    result = dict(cases=int(c.size),forced_edit=avg(c),decision=avg(w),regret=avg(loss),
                  always=avg((b+c)/2),no_withdrawal=avg(forced),random_retention=avg(chance),
                  withdrawal_contribution=avg(-rolled.astype(float)*c/2), decisions={})
    for i,k in enumerate(NAMES):
        active = actions==i
        wrong = active & (c<0 if i==2 else c>0)
        pos,neg = active&(c>0),active&(c<0)
        def affected(mask):
            hit = journals(mask.astype(float),counts)>0
            return int(np.sum(hit.reshape(-1,len(counts)).any(axis=0)))
        result["decisions"][k] = dict(total=int(active.sum()),positive=int(pos.sum()),negative=int(neg.sum()),
                                       ties=int((active&(c==0)).sum()),positive_journals=affected(pos),
                                       negative_journals=affected(neg),error_share_all=avg(wrong),
                                       terminal_loss=avg(wrong*np.abs(c)),regret=avg(active*loss))
    return result


def change_summary(gains, earlier, later, counts):
    rows = compare(gains,earlier,later)
    return {k:dict(mean=float(journals(v.astype(float),counts).mean()),
                   count=int(np.count_nonzero(v))) for k,v in rows.items()}
