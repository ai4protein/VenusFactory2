"""Small algebra of local climatology forecasts. Programs never execute Python."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

# Each instruction updates the current monthly forecast. The initial value is
# the same ten-year average in every trial. No saved fitted values are allowed.
OPS = ("mean", "median", "decay", "trend", "pool")
MAX_STEPS = 10


@dataclass(frozen=True)
class Forecast:
    task: str
    years: np.ndarray

    def __post_init__(self):
        if self.task not in ("temp", "rain") or self.years.shape != (30, 12):
            raise ValueError("Expected thirty years of one monthly climate variable")

    @property
    def valid(self):
        return bool(np.isfinite(self.years).all())

    @property
    def scale(self):
        return np.maximum(self.years.std(axis=0), 1.0 if self.task == "temp" else 0.1)

    def predict(self, program):
        if len(program) > MAX_STEPS:
            raise ValueError("Program exceeds the forecast horizon budget")
        if not self.valid:
            return None
        base = self.years[-10:].mean(axis=0)
        value = base
        for op, k, alpha in program:
            if (
                type(k) is not int
                or not 3 <= k <= 30
                or type(alpha) not in (float, int)
                or not math.isfinite(alpha)
                or not -1.5 <= alpha <= 1.5
            ):
                raise ValueError("Invalid forecast coefficient")
            y = self.years[-k:]
            if op == "mean":
                estimate = y.mean(axis=0)
            elif op == "median":
                estimate = np.median(y, axis=0)
            elif op == "decay":
                estimate = np.average(self.years, axis=0, weights=np.exp(-np.arange(29, -1, -1) / k))
            elif op == "trend":
                t = np.arange(k) - (k - 1) / 2
                estimate = y.mean(axis=0) + ((k + 10) / 2) * (t @ y) / (t @ t)
            elif op == "pool":
                # Pool anomalies, not raw monthly values at opposite seasons.
                center = y.mean(axis=0)
                anomaly = (value - center) / self.scale
                estimate = center + self.scale * anomaly.mean()
            elif op == "rescale" and k == 10:
                value = base + alpha * (value - base)
                continue
            else:
                raise ValueError("Unknown climate instruction")
            value = value + alpha * (estimate - value)
        if not np.isfinite(value).all():
            return None
        if self.task == "rain":
            value = np.maximum(value, 0)
        return value.tolist()

    def loss(self, prediction, target):
        if target.shape != (10, 12):
            raise ValueError("Expected a ten-year scoring window")
        if prediction is None or not self.valid or not np.isfinite(target).all():
            return 5.0
        p = np.array(prediction, dtype=float)
        if p.shape != (12,) or not np.isfinite(p).all():
            return 5.0
        return float(np.minimum(5.0, np.abs(p - target.mean(axis=0)) / self.scale).mean())

    def correction(self, prediction, base):
        if prediction is None or base is None:
            return np.zeros(12)
        return (np.asarray(prediction) - base) / self.scale


NORMAL = [["mean", 30, 1.0]]
