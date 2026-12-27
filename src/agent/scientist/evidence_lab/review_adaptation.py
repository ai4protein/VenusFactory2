"""Learn a rule for adapting a review policy to a single new calibration packet.

This offline module operates on completed count differences only. It has no
provider, persistence, deployment or policy-registry dependencies. Callers
own the split, provenance and window budgets. Every stratum is one ordered
pair of screeners. The gate function sees only the active prefixes.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations
from math import fsum, isfinite, sqrt

TARGETS = (4, 2, 1)
N_FEATURES = 3
SCALE = 10**7
PENALTY = 8.0
Weights = tuple[int, int, int]


@dataclass(frozen=True, slots=True)
class Window:
    """Difference in correct labels, disagreement count and positive-call shift."""

    gain: int
    disagreements: int
    shift: int

    def __post_init__(self):
        n = self.disagreements
        if type(n) is not int or not 0 <= n <= 10**6:
            raise ValueError("Invalid number of disagreements")
        for v in (self.gain, self.shift):
            if type(v) is not int or abs(v) > n or (n - v) % 2:
                raise ValueError("Inconsistent binary comparison")

    def features(self):
        return (self.gain, self.disagreements, self.shift)


Offer = tuple[Window, ...]
Panel = tuple[Offer, ...]


def _check_cases(cases, count, length):
    if type(cases) is not tuple or len(cases) != count or any(
        type(case) is not tuple or len(case) != length or
        any(type(w) is not Window for w in case) for case in cases
    ):
        raise ValueError("Wrong number of offers or visible windows")


def _sums(offer):
    return tuple(map(sum, zip(*(w.features() for w in offer), strict=True)))


def _weights(value):
    if type(value) is not tuple or len(value) != N_FEATURES or any(type(i) is not int for i in value):
        raise ValueError("Three integer score coefficients required")


def choices(prefixes: Panel, gate: int, weights: Weights) -> tuple[tuple[int, ...], ...]:
    """Equiprobable sets of advances, indexed within the currently active panel."""
    if type(gate) is not int or not 0 <= gate < len(TARGETS):
        raise ValueError("Unknown gate")
    k = TARGETS[gate]
    _check_cases(prefixes, 2*k, gate+1)
    _weights(weights)
    scores = [sum(a*b for a, b in zip(_sums(row), weights, strict=True)) for row in prefixes]
    cutoff = sorted(scores, reverse=True)[k-1]
    above = tuple(i for i, v in enumerate(scores) if v > cutoff)
    tied = [i for i, v in enumerate(scores) if v == cutoff]
    return tuple(tuple(sorted(above + extra)) for extra in combinations(tied, k-len(above)))


def expected(panel: Panel, policies: tuple[Weights, Weights, Weights]) -> Fraction:
    """Average over boundary ties before advancing, including the downstream effects."""
    _check_cases(panel, 8, 4)
    if type(policies) is not tuple or len(policies) != 3:
        raise ValueError("Supply three policies")
    states = {tuple(range(8)): Fraction(1)}
    value = Fraction(0)
    for gate, weights in enumerate(policies):
        following = {}
        for active, mass in states.items():
            options = choices(tuple(panel[i][:gate+1] for i in active), gate, weights)
            weight = mass / len(options)
            for option in options:
                chosen = tuple(active[j] for j in option)
                value += weight * sum(panel[i][gate+1].gain for i in chosen)
                following[chosen] = following.get(chosen, 0) + weight
        if sum(following.values()) != 1:
            raise ArithmeticError("Lost probability mass")
        states = following
    return value


def _center(rows):
    # Each stratum gets its own intercept. It cancels when ranking within it.
    mean = tuple(fsum(v)/len(rows) for v in zip(*rows, strict=True))
    return tuple(tuple(x-y for x, y in zip(row, mean, strict=True)) for row in rows)


@dataclass(frozen=True, slots=True)
class Packet:
    """One completed packet. Each ordered pair supplies four four-window offers.

    Keys are provenance checks for accidental reuse, not regression inputs.
    Keep the same units and set of strata in every packet.
    """

    key: int
    strata: tuple[Panel, ...]
    slots: int

    def __post_init__(self):
        if type(self.key) is not int or self.key < 0 or type(self.slots) is not int or self.slots < 1:
            raise ValueError("Invalid key or window size")
        if type(self.strata) is not tuple or not 1 <= len(self.strata) <= 64:
            raise ValueError("One to 64 directed strata required")
        for panel in self.strata:
            _check_cases(panel, 4, 4)
            if any(w.disagreements > self.slots for row in panel for w in row):
                raise ValueError("Window exceeds its budget")

    def rows(self, blind=False, order=(0, 1, 2, 3)):
        """The optional common permutation moves only next-window outcomes."""
        if type(blind) is not bool or type(order) is not tuple or len(order) != 4 or any(
            type(i) is not int for i in order
        ) or sorted(order) != list(range(4)):
            raise ValueError("Bad feature control or permutation")
        for panel in self.strata:
            for n in (1, 2, 3):
                features = []
                for offer in panel:
                    gain, disagreements, shift = _sums(offer[:n])
                    features.append((0 if blind else gain/n, disagreements/n, shift/n))
                y = [panel[i][n].gain for i in order]
                for x, target in zip(_center(features), y, strict=True):
                    yield x, target - sum(y)/4


def _distinct(packets):
    if type(packets) is not tuple or not 1 <= len(packets) <= 128:
        raise ValueError("Expected a non-empty bounded history")
    if any(type(h) is not Packet for h in packets) or len({h.key for h in packets}) != len(packets):
        raise ValueError("Missing or repeated packet")
    if len({(p.slots, len(p.strata)) for p in packets}) != 1:
        raise ValueError("Mismatched budgets or number of strata")


def _dot(x, y):
    return fsum(a*b for a, b in zip(x, y, strict=True))


def _ridge(rows, width):
    # Cholesky factorization of the small positive definite regularized Gram matrix.
    gram = [[PENALTY * (i == j) for j in range(width)] for i in range(width)]
    rhs = [0.0] * width
    for x, y in rows:
        for i, xi in enumerate(x):
            rhs[i] += xi * y
            for j in range(i+1):
                gram[i][j] += xi*x[j]
    for i in range(width):
        for j in range(i+1):
            r = gram[i][j] - _dot(gram[i][:j], gram[j][:j])
            gram[i][j] = sqrt(r) if i == j else r/gram[j][j]
        rhs[i] = (rhs[i] - _dot(gram[i][:i], rhs[:i])) / gram[i][i]
    for i in reversed(range(width)):
        rhs[i] = (rhs[i] - fsum(gram[j][i]*rhs[j] for j in range(i+1, width))) / gram[i][i]
    return tuple(rhs)


def _round(vector):
    return tuple(round(v*SCALE) for v in vector)


def pooled(packets: tuple[Packet, ...]) -> Weights:
    """Ordinary calibration on all the supplied data with no outer learning."""
    _distinct(packets)
    return _round(_ridge((row for p in packets for row in p.rows()), N_FEATURES))


def _cross(x, b):
    return x + tuple(v*w for v in x for w in b)


@dataclass(frozen=True, slots=True)
class Update:
    """Affine correction to a newly estimated vector. No held-out information."""

    keys: tuple[int, ...]
    slots: int
    count: int
    blind: bool
    coefficients: tuple[float, ...]

    def __post_init__(self):
        if (type(self.keys) is not tuple or not 1 <= len(self.keys) <= 128
                or any(type(k) is not int or k < 0 for k in self.keys)
                or len(set(self.keys)) != len(self.keys)
                or type(self.slots) is not int or self.slots < 1
                or type(self.count) is not int or not 1 <= self.count <= 64
                or type(self.blind) is not bool
                or type(self.coefficients) is not tuple or len(self.coefficients) != 12
                or any(type(v) is not float or not isfinite(v) for v in self.coefficients)):
            raise ValueError("Malformed learned update")

    @property
    def prior(self) -> Weights:
        return _round(self.coefficients[:3])

    def unchanged_gain(self) -> Update:
        """Keep the fitted intercept while resetting only the linear map to identity."""
        return Update(self.keys, self.slots, self.count, self.blind, self.coefficients[:3] + (0.0,)*9)

    def adapt(self, packet: Packet, order=(0, 1, 2, 3)) -> Weights:
        if (type(packet) is not Packet or packet.key in self.keys
                or packet.slots != self.slots or len(packet.strata) != self.count):
            raise ValueError("Calibration must be new and match the training design")
        b = _ridge(packet.rows(self.blind, order), N_FEATURES)
        c = self.coefficients
        return _round(c[i] + b[i] + _dot(c[3+3*i:6+3*i], b) for i in range(3))


def fit(packets: tuple[Packet, ...], *, blind=False) -> Update:
    """Learn from adjacent closed packets. A single packet leaves the map unchanged."""
    _distinct(packets)
    if type(blind) is not bool:
        raise ValueError("Expected a boolean feature control")

    def transitions():
        for past, current in zip(packets, packets[1:]):
            b = _ridge(past.rows(blind), N_FEATURES)
            for x, y in current.rows(blind):
                # Regularize the change in the map around the identity, not zero.
                yield _cross(x, b), y - _dot(x, b)

    return Update(tuple(p.key for p in packets), packets[0].slots, len(packets[0].strata),
                  blind, _ridge(transitions(), 12))
