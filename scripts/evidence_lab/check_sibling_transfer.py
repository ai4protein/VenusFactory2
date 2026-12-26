"""Independent, read-only integer replay of a sibling-study transfer panel."""
from fractions import Fraction
from math import isfinite
from numbers import Integral, Real

from .check_sibling import act


_CONTRASTS = ("since1", "since3", "sham", "retain_all", "pooled", "fixed",
              "sibling", "growth", "withdraw", "balanced")


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _ints(values, width, name):
    _require(len(values) == width and all(isinstance(x, Integral) and
             not isinstance(x, bool) for x in values), name)
    return tuple(map(int, values))


def _close(observed, expected, name):
    _require(isinstance(observed, Real) and not isinstance(observed, bool) and isfinite(observed)
             and abs(observed - float(expected)) < 1e-11, name)


def _continue(rule, row):
    """Continuation on forced entry, including when all early inputs are zero."""
    h, x, y, u, v, _, _ = row
    a, b = 20*(x+y), 20*(u+v)
    features = (h, a, b, h if h*(a+b) < 0 else 0, a if x*y > 0 else 0,
                b if u*v > 0 else 0, a+b if a*b > 0 else 0)
    return sum(t*k for t, k in zip(features, rule["keep"], strict=True)) > 0


def _pool(row):
    h, a, d, b, e, c, f = row
    if h+a+d <= 0:
        return 0
    return b+e + (c+f if h+a+d+b+e > 0 else 0)


def _submitted(event):
    return event["parent"] if event["proposal"] is None else event["proposal"]


def _path(histories, path):
    real, sham, local = (histories[f"{path}-{a}"] for a in ("true", "sham", "local"))
    _require(all(len(x) == 5 for x in (real, sham, local)), "generation count")
    for g in range(1, 5):
        _require(real[g]["parent"] == local[g]["parent"] == real[g-1]["retained"],
                 f"sibling parents differ on path {path}, generation {g+1}")
    retained = [real[i]["retained"] for i in (0, 2, 4)] + [sham[4]["retained"]]
    siblings = [(_submitted(real[i]), _submitted(local[i])) for i in range(1, 5)]
    return retained, siblings


def verify(ledger, rows, unit, record):
    """Reconstruct the ten paired matrices, the four local effects and final diagnostics.

    Raw gains are sums over four scored groups. Contrast numerators have
    one extra factor of two except where two orientations are already added.
    All terminal signs, including ties, refer to the original orientation.
    """
    _require(type(unit) is int and unit in (200000, 360000), "group credit scale")
    if hasattr(rows, "tolist"):
        rows = rows.tolist()
    n = len(rows)
    _require(n > 0 and all(len(packet) == 48 for packet in rows), "packet size")
    data = [[_ints(row, 7, "evidence") for row in packet] for packet in rows]
    contrasts = record["contrasts"]
    _require(set(contrasts) == set(_CONTRASTS), "contrast names")
    for name, table in contrasts.items():
        _require(len(table) == 12, name+" paths")
        for series in table:
            _ints(series, n, name+" packets")

    counts = {k: [0, 0, 0] for k in ("actions", "mistakes", "ties")}
    effects = [0]*4
    refusal = 0
    matched = Fraction(0)
    for path in range(1, 13):
        retained, siblings = _path(ledger["histories"], path)
        final = retained[2]
        for j, packet in enumerate(data):
            totals = dict.fromkeys(_CONTRASTS, 0)
            admitted = withdrawn = admitted_c = withdrawn_c = 0
            for row in packet:
                _, a1, a2, b1, b2, c1, c2 = row
                a, b, c = a1+a2, b1+b2, c1+c2
                returns = (0, b, b+c)
                first, third, choice, sham = (act(k, row) for k in retained)
                gain = returns[choice]
                counts["actions"][choice] += 1
                counts["ties"][choice] += c == 0
                counts["mistakes"][choice] += (c < 0 if choice == 2 else c > 0)
                keep = _continue(final, row)
                if not choice:
                    refusal -= returns[2 if keep else 1]
                else:
                    _require(keep == (choice == 2), "continuation discrepancy")
                    admitted += 1
                    admitted_c += c
                    if choice == 1:
                        withdrawn += 1
                        withdrawn_c += c
                old_fixed = 0 if a <= 0 else (b+c if a+b > 0 else b)
                pooled = _pool(row)
                for key, baseline in (("since1", returns[first]), ("since3", returns[third]),
                                      ("sham", returns[sham]), ("retain_all", b+c),
                                      ("pooled", pooled), ("fixed", old_fixed)):
                    totals[key] += 2*(gain-baseline)
                totals["withdraw"] += 2*(gain - (b+c if choice else 0))
                mirror = tuple(-v for v in row)
                mirror_action = act(final, mirror)
                _require(not (choice == mirror_action == 2), "retention in both directions")
                totals["balanced"] += gain - pooled - returns[mirror_action] - _pool(mirror)
                local_delta = []
                for g, (offered, other) in enumerate(siblings):
                    delta = returns[act(offered, row)] - returns[act(other, row)]
                    effects[g] += delta
                    local_delta.append(delta)
                totals["sibling"] += 2*local_delta[3]
                totals["growth"] += 2*(local_delta[3]-local_delta[0])
            if admitted:
                # Expected foregone C under a uniform draw of the same number of
                # withdrawals, conditional on this path's admissions in this packet.
                matched += Fraction(withdrawn*admitted_c, admitted) - withdrawn_c
            _require(totals["withdraw"] == -2*withdrawn_c, "withdrawal accounting")
            for key, expected in totals.items():
                _require(int(contrasts[key][path-1][j]) == expected,
                         f"{key} path {path} packet {j+1}")

    denominator = 4*48*unit*12*n
    summary = record["final"]
    for key, expected in counts.items():
        _require(_ints(summary[key], 3, key) == tuple(expected), key+" mismatch")
    _close(summary["refusal"], Fraction(refusal, denominator), "refusal")
    _close(summary["matched"], matched / denominator, "matched")
    _require(len(record["effect"]) == 4, "effect generations")
    for g, delta in enumerate(effects, 2):
        _close(record["effect"][g-2], Fraction(delta, denominator), f"effect G{g}")
    return dict(verified=True, contrasts=len(_CONTRASTS), paths=12, packets=n,
                matched_cells=12*n*len(_CONTRASTS), original_decisions=sum(counts["actions"]),
                final_counts=9, final_means=2, sibling_means=4)
