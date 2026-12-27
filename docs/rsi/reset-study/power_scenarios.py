"""Planning sensitivity only. Inputs are historical precision estimates, not outcomes."""
from dataclasses import dataclass, asdict
from hashlib import sha256
from pathlib import Path
import json
import math

import numpy as np


@dataclass(frozen=True)
class Scenario:
    key: str
    paths: int
    cases: int
    path_sd: float
    persistence: float
    failure: float


SCENARIOS = (
    Scenario("reference", 12, 1, .10, .5, .04),
    Scenario("paths", 48, 1, .10, .5, .04),
    Scenario("cases", 12, 2, .10, .5, .04),
    Scenario("both", 48, 2, .10, .5, .04),
    Scenario("persistent", 12, 1, .05, .9, .04),
    Scenario("volatile", 12, 1, .20, .0, .10),
)
EFFECTS = (.05, .10, .20, .40)
CALIBRATION, VALIDATION = 12_000, 20_000
HERE = Path(__file__).resolve().parent


def innovation(rng, shape):
    """Last two axes index arm and outcome. Each pair has correlation 0.5."""
    z = rng.standard_normal((*shape, 2, 2))
    q = math.sqrt(.75)
    z[..., 1] = .5*z[..., 0] + q*z[..., 1]
    z[..., 1, :] = .5*z[..., 0, :] + q*z[..., 1, :]
    return z


def evolve(scenario, scales, rng, n):
    """Common program noise across panels and common panel noise across paths.

    Return the intercept and slope of each simulated paired contrast as a
    function of a common signal. Axes are trial, segment, panel and outcome.
    """
    p = scenario.paths
    rho = scenario.persistence
    eta = math.sqrt(1-rho*rho)
    path = panel = None
    diffs = []
    for step in range(5):
        dx = innovation(rng,(n,p))*scenario.path_sd
        dz = innovation(rng,(n,2))*scales[None,:,None,:]/math.sqrt(scenario.cases)
        if step == 0:
            dx[..., 1, :] = dx[..., 0, :]
            dz[..., 1, :] = dz[..., 0, :]
            path, panel = dx, dz
        else:
            path = rho*path + eta*dx
            panel = rho*panel + eta*dz
        fresh = path[..., None, :] + panel.transpose(0,2,1,3)[:, None, ...]
        if step == 0:
            initial = fresh[:, :, 0]*(rng.random((n,p)) >= scenario.failure)[..., None, None]
            retained = initial
            amount = np.zeros((n,p))
            continue
        delivered = rng.random((n,p,2)) >= scenario.failure
        retained = np.where(delivered[..., 0, None, None], fresh[:, :, 0], retained)
        restarted = np.where(delivered[..., 1, None, None], fresh[:, :, 1], initial)
        amount = np.where(delivered[..., 0], step/2, amount)
        if step in (2,4):
            diffs.append(((retained-restarted).mean(axis=1),amount.mean(axis=1)))
    # The G1 contrast cancels because the two arms share their initial state.
    (a,x),(b,y) = diffs
    return np.stack([a,b-a],axis=1), np.stack([x,y-x],axis=1)


def draws(scenario, scales, role, n):
    key = f"reset-power-v1|{scenario.key}|{role}"
    rng = np.random.Generator(np.random.PCG64(int.from_bytes(sha256(key.encode()).digest(),"big")))
    chunks = [evolve(scenario, scales, rng, min(256,n-i)) for i in range(0,n,256)]
    return tuple(np.concatenate(a) for a in zip(*chunks))


def proportion(mask):
    n = len(mask)
    observed = float(mask.mean())
    z = 1.959963984540054
    center = (observed+z*z/(2*n))/(1+z*z/n)
    radius = z*math.sqrt(observed*(1-observed)/n+z*z/(4*n*n))/(1+z*z/n)
    return dict(events=int(mask.sum()), trials=n, probability=observed,
                wilson=[max(0.,center-radius),min(1.,center+radius)])


def break_even(intercept, slopes, limit):
    if np.any(slopes<0):
        raise ValueError("Signal declined despite cumulative delivery")
    target = limit-intercept
    expanded = slopes[...,None,None]
    thresholds = np.divide(target, expanded, out=np.where(target < 0,-np.inf,np.inf),
                           where=expanded>0)
    needed = np.sort(thresholds.max(axis=(1,2,3)))
    index = math.ceil(.80*len(needed))-1
    value = float(needed[index])
    if value == math.inf:
        return None
    # A quotient rounded by one unit need not change the rounded sum. Verify
    # strict inequalities in the original scale, including the predecessor.
    def enough(gain):
        hits = (intercept+expanded*gain > limit).all(axis=(1,2,3))
        return np.count_nonzero(hits)>index
    if enough(0.):
        return 0.
    hi = max(0.,math.nextafter(value,math.inf))
    if hi>0 and enough(hi) and not enough(math.nextafter(hi,0.)):
        return hi
    hi = max(hi,1.)
    while not enough(hi):
        hi *= 2.
        if not math.isfinite(hi):
            return None
    lo = 0.
    while math.nextafter(lo,math.inf)<hi:
        mid = lo + (hi-lo)/2.
        if enough(mid):
            hi = mid
        else:
            lo = mid
    return hi


def estimate(scenario, scales, calibration=CALIBRATION, validation=VALIDATION):
    null,_ = draws(scenario, scales, "calibration", calibration)
    sd = null.std(axis=0,ddof=1)
    if np.any(sd<=0) or not np.isfinite(sd).all():
        raise ValueError("Degenerate scale")
    crit = float(np.quantile((null/sd).max(axis=(1,2,3)),.95,method="higher"))
    limit = crit*sd
    intercept, slopes = draws(scenario, scales, "validation", validation)
    any_fp = (intercept > limit).any(axis=(1,2,3))
    detection = {}
    for effect in EFFECTS:
        passed = (intercept+slopes[...,None,None]*effect) > limit
        detection[f"{effect:.2f}"] = dict(joint=proportion(passed.all(axis=(1,2,3))),
                                         late_D=proportion(passed[:,1,:,1].all(axis=1)))
    return dict(scenario=asdict(scenario), journals=360+348*scenario.cases,
                critical_value=crit,sd=sd.tolist(),limits=limit.tolist(),
                null_any=proportion(any_fp), detection=detection,
                joint_80=break_even(intercept,slopes,limit))


def run():
    raw = (HERE/"precision_exact.json").read_bytes().replace(b"\r\n",b"\n")
    old = json.loads(raw)
    scales = np.asarray([[old[p]["comparisons"]["conditional "+m]["bootstrap_sd"]
                          for m in ("U","D")] for p in ("one","two")])
    rows = [estimate(s,scales) for s in SCENARIOS]
    return dict(simulation_only=True,calibration=CALIBRATION,validation=VALIDATION,
                precision_sha256=sha256(raw).hexdigest(),panel_scales=scales.tolist(),
                axes=["early_late","one_two","U_D"],scenarios=rows,
                reference_passes=rows[0]["detection"]["0.10"]["joint"]["probability"]>=.8)


if __name__=="__main__":
    print(json.dumps(run(),allow_nan=False,sort_keys=True,indent=2))
