"""Offline synthetic records for the nClimDiv split and temporal access boundary."""

import hashlib

import numpy as np
import pytest

from agent.scientist.climate import observations as obs

IDS = ("0101", "0102", "0103", "0105", "0701", "0702", "4901", "5001")


def record(uid, element, year, values):
    body = "".join(f"{v:>7}" for v in values)
    return f"{uid}{element}{year}{body}   \n".encode("ascii")


def repin(monkeypatch, path, data):
    path.write_bytes(data)
    monkeypatch.setitem(obs.PINS, path.name, hashlib.sha256(data).hexdigest())


@pytest.fixture
def files(tmp_path, monkeypatch):
    monkeypatch.setattr(obs, "_ID_HASH", hashlib.sha256("".join(IDS).encode("ascii")).hexdigest())
    for task, element in [("temp", "02"), ("rain", "01")]:
        data = []
        for uid in reversed(IDS):
            first = {"49": 1991, "50": 1925}.get(uid[:2], 1895)
            for year in range(2026, first - 1, -1):
                data.append(record(uid, element, year, [year - 2000 if year >= 2000 else 0, *range(1, 12)]))
        repin(monkeypatch, tmp_path / obs.FILES[task], b"".join(data))
    return tmp_path


def test_catalogue_uses_observed_ids_and_no_measurements(files, monkeypatch):
    monkeypatch.setattr(obs, "_months", lambda *_: pytest.fail("parsed a value for the manifest"))
    p = obs.manifest(files)
    assert p["states"] == {
        "01": {"history": "0101", "adapt": "0102", "evaluation": ["0105", "0103"], "region": "east south central"}
    }
    assert p["excluded"]["07"] == {"reason": "fewer_than_three_divisions", "divisions": ["0701", "0702"]}
    assert p["excluded"]["49"]["reason"] == p["excluded"]["50"]["reason"] == "outside_conus"
    assert set(obs._REGION) == {f"{i:02d}" for i in range(1, 49)}
    assert len(set(obs._REGION.values())) == 9
    assert obs._REGION["04"] == "pacific"
    assert obs._REGION["17"] == "new england"


@pytest.mark.parametrize("reveal", [False, True])
def test_only_parse_permitted_years(files, monkeypatch, reveal):
    last = 2024 if reveal else 2014
    cutoffs = {"0101": 2004, "0102": 2014, "0105": last, "0103": last}
    parse = obs._months

    def guarded(row, task):
        assert int(row[6:10]) <= cutoffs[row[:4].decode("ascii")]
        return parse(row, task)

    monkeypatch.setattr(obs, "_months", guarded)
    arrays = obs.load(files, reveal=True) if reveal else obs.load(files)
    assert len(arrays) == 8
    for uid, year in cutoffs.items():
        for task in ("temp", "rain"):
            data = arrays[task, uid]
            assert data.shape == (year - 1894, 12)
            np.testing.assert_array_equal(data[-1], [year - 2000, *range(1, 12)])


@pytest.mark.parametrize("reveal", ["False", 1, None])
def test_reveal_is_explicit(tmp_path, reveal):
    with pytest.raises(TypeError, match="boolean"):
        obs.load(tmp_path, reveal=reveal)


@pytest.mark.parametrize(
    "task,limits,missing",
    [("temp", (-50, 140), -99.9), ("rain", (0, 99.99), -9.99)],
)
def test_invalid_months_never_shrink_the_sample(task, limits, missing):
    values = [*limits, missing, "NaN", "inf", "bad", "", 141, *range(4)]
    parsed = obs._months(record("0101", "02", 2001, values), task)
    assert parsed[:2] == list(limits)
    assert np.isnan(parsed[2:8]).all()
    assert parsed[8:] == list(range(4))


def test_input_pin_before_value_access(files):
    path = files / obs.FILES["rain"]
    path.write_bytes(path.read_bytes().replace(b"     11   ", b"     10   ", 1))
    with pytest.raises(ValueError, match="Unpinned"):
        obs.load(files)


@pytest.mark.parametrize(
    "action,error",
    [
        ("duplicate", "Duplicate"),
        ("omit_year", "year coverage"),
        ("omit_id", "catalogue"),
        ("element", "header"),
        ("truncated", "width"),
    ],
)
def test_invalid_record_structure_after_checksum(files, monkeypatch, action, error):
    path = files / obs.FILES["temp"]
    rows = path.read_bytes().splitlines(keepends=True)
    if action == "duplicate":
        rows.append(rows[-1])
    elif action == "omit_year":
        rows.pop()
    elif action == "omit_id":
        rows = [row for row in rows if not row.startswith(b"0101")]
    elif action == "element":
        rows[0] = rows[0][:4] + b"01" + rows[0][6:]
    else:
        rows[0] = rows[0][:10] + b"\n"
    repin(monkeypatch, path, b"".join(rows))
    with pytest.raises(ValueError, match=error):
        obs.manifest(files)
