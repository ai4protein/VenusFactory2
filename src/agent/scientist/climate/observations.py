"""Read the pinned NOAA nClimDiv release and isolate the evaluation decade."""

from __future__ import annotations

import hashlib
from collections import defaultdict
from pathlib import Path

import numpy as np

FILES = {"temp": "climdiv-tmpcdv-v1.0.0-20261207", "rain": "climdiv-pcpndv-v1.0.0-20261207"}
PINS = {
    FILES["temp"]: "75957044bd7676bdb647159952e2d632b00a6548b069fa72eb64784cdedebf11",
    FILES["rain"]: "f8fb6e1026d12b9c7f0cf58f29adeb16107322f665b7b204fe2d039448a4f70b",
}
# Digest of the sorted, concatenated four-digit IDs. NOAA division codes can have gaps.
_ID_HASH = "2bdcb9c932d17e9322ee4526f64ce64cc13c1e1f018ca9b4447e1ae33cd7f64f"
# NOAA state codes (divisional-readme.txt), distinct from the FIPS numbering in
# https://www2.census.gov/geo/docs/maps-data/maps/reg_div.txt
_REGIONS = {
    "new england": "06 17 19 27 37 43",
    "middle atlantic": "28 30 36",
    "east north central": "11 12 20 33 47",
    "west north central": "13 14 21 23 25 32 39",
    "south atlantic": "07 08 09 18 31 38 44 46",
    "east south central": "01 15 22 40",
    "west south central": "03 16 34 41",
    "mountain": "02 05 10 24 26 29 42 48",
    "pacific": "04 35 45",
}
_REGION = {state: region for region, codes in _REGIONS.items() for state in codes.split()}
_ELEMENT = {"temp": b"02", "rain": b"01"}
_LIMITS = {"temp": (-50.0, 140.0), "rain": (0.0, 99.99)}
_START = 1895
_RELEASE = 2026


def _index(folder: Path, task: str) -> dict[str, dict[int, bytes]]:
    """Validate every header, keeping the measurements opaque."""
    name = FILES[task]
    data = (folder / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != PINS[name]:
        raise ValueError(f"Unpinned climate file: {name}")
    records = defaultdict(dict)
    for row in data.splitlines():
        if len(row) != 97 or not row[:10].isdigit() or row[4:6] != _ELEMENT[task]:
            raise ValueError(f"Invalid {task} record header or width")
        uid, year = row[:4].decode("ascii"), int(row[6:10])
        if year in records[uid]:
            raise ValueError(f"Duplicate {task} division-year {uid}/{year}")
        records[uid][year] = row
    digest = hashlib.sha256("".join(sorted(records)).encode("ascii")).hexdigest()
    if digest != _ID_HASH:
        raise ValueError(f"Unexpected {task} division catalogue")
    for uid, years in records.items():
        first = {"49": 1991, "50": 1925}.get(uid[:2], _START)
        if years.keys() != set(range(first, _RELEASE + 1)):
            raise ValueError(f"Incomplete {task} year coverage for {uid}")
    return dict(records)


def _catalogue(folder: Path) -> tuple[dict, dict]:
    files = {task: _index(folder, task) for task in FILES}
    divisions = defaultdict(list)
    for uid in sorted(files["temp"]):
        divisions[uid[:2]].append(uid)

    def rank(uid):
        return hashlib.sha256(("climate-rq3-v1/" + uid).encode("ascii")).digest(), uid

    states, excluded = {}, {}
    for state, ids in divisions.items():
        if state not in _REGION or len(ids) < 3:
            reason = "outside_conus" if state not in _REGION else "fewer_than_three_divisions"
            excluded[state] = {"reason": reason, "divisions": ids}
            continue
        history, adapt, *evaluation = sorted(ids, key=rank)
        states[state] = {"region": _REGION[state], "history": history, "adapt": adapt, "evaluation": evaluation}
    return {"states": states, "excluded": excluded, "sha256": PINS.copy()}, files


def manifest(folder: Path) -> dict:
    """Assign distinct historical, adaptation and evaluation divisions from headers alone."""
    return _catalogue(folder)[0]


def _months(row: bytes, task: str) -> list[float]:
    # NOAA fields 11–94 contain twelve right-justified monthly values.
    lo, hi = _LIMITS[task]
    values = []
    for offset in range(10, 94, 7):
        try:
            value = float(row[offset : offset + 7])
        except ValueError:
            value = np.nan
        values.append(value if lo <= value <= hi else np.nan)
    return values


def load(folder: Path, *, reveal: bool = False) -> dict[tuple[str, str], np.ndarray]:
    """Return years from 1895 in order, in degrees Fahrenheit or inches.

    History ends in 2004 and adaptation ends in 2014. Only evaluation divisions
    gain the 2015–2024 target decade on explicit reveal. Keep invalid months as NaN.
    """
    if type(reveal) is not bool:
        raise TypeError("reveal must be a boolean")
    plan, files = _catalogue(folder)
    result = {}
    for state in plan["states"].values():
        cutoffs = {state["history"]: 2004, state["adapt"]: 2014}
        cutoffs.update(dict.fromkeys(state["evaluation"], 2024 if reveal else 2014))
        for uid, last in cutoffs.items():
            for task, records in files.items():
                values = [_months(records[uid][year], task) for year in range(_START, last + 1)]
                result[task, uid] = np.asarray(values, dtype=np.float64)
    return result
