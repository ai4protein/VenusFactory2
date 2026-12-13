"""Fixed, catalogue-blind period measurements on LINEAR photometry."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import tarfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

CURVES = "allLINEARfinal_dat.tar.gz"
CATALOG = "LINEARattributesFinalApr2013.dat.gz"
PINS = {
    CURVES: "732c7d861c9b24f11b679f744e80f92940c2e654e9307b0a09ba55a7d7823304",
    CATALOG: "a4f71e2b3f7d3a86f5ecc60852c95e8f783e2e58a57a40b4e9ad6474d4612f47",
}
SIDEREAL = 1.002737909
COUNT = 40
WIDTH = 128


def require(test, message):
    if not test:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as output:
        json.dump(value, output, sort_keys=True, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
        output.write("\n")


def read(path):
    return json.loads(path.read_bytes())


def metadata(folder):
    for name, checksum in PINS.items():
        require(sha(folder / name) == checksum, "Input digest mismatch: " + name)
    sky = {}
    with gzip.open(folder / CATALOG, "rt", encoding="ascii") as catalog:
        for row in catalog:
            if not row.strip() or row.startswith("#"):
                continue
            ra, dec, _ = row.split(maxsplit=2)
            uid = int(row.rsplit(maxsplit=1)[1])
            require(uid not in sky, "Duplicated LINEAR ID")
            sky[uid] = (float(ra), float(dec))
    return sky


def allocate(sky, curve_ids):
    common = sorted(sky.keys() & curve_ids)
    lon, lat = np.deg2rad([sky[i] for i in common]).T
    xyz = np.column_stack((np.cos(lon) * np.cos(lat), np.sin(lon) * np.cos(lat), np.sin(lat)))
    close = set()
    cut = np.cos(np.deg2rad(30 / 3600))
    for i in range(0, len(common), 200):
        a, b = np.where(xyz[i : i + 200] @ xyz.T >= cut)
        close.update(common[j] for j in b[i + a != b])

    def rank(uid):
        return (hashlib.sha256(f"linear-rq3-v1/{uid}".encode()).hexdigest(), uid)

    ordered = sorted(set(common) - close, key=rank)
    n = COUNT * WIDTH
    require(len(ordered) >= n, "Insufficient eligible stars")
    return {
        "lineages": [ordered[k : k + WIDTH] for k in range(0, n, WIDTH)],
        "excluded": {
            "no_curve": sorted(sky.keys() - curve_ids),
            "no_catalogue": sorted(curve_ids - sky.keys()),
            "near_pair": sorted(close),
            "unallocated": ordered[n:],
        },
        "matched": len(common),
        "inputs": PINS,
    }


def memberships(plan):
    rows = plan["lineages"]
    require(len(rows) == COUNT and all(len(row) == WIDTH for row in rows), "Incomplete split")
    flat = [uid for row in rows for uid in row]
    require(len(set(flat)) == len(flat) and all(type(i) is int for i in flat), "Star leakage or invalid ID")
    return flat


def refine(t, y, w, centers):
    """Fit an intercept plus a sinusoid at exact times around each coarse peak."""
    grid = np.asarray(centers)[:, None] + np.arange(-6, 7) * (0.05 / t[-1])
    phase = 2 * np.pi * grid.reshape(-1, 1) * t
    si, co = np.sin(phase), np.cos(phase)
    si -= (si @ w)[:, None]
    co -= (co @ w)[:, None]
    ss, cc, sc = (si * si) @ w, (co * co) @ w, (si * co) @ w
    a, b = si @ (w * y), co @ (w * y)
    power = (a * a * cc + b * b * ss - 2 * a * b * sc) / np.maximum(ss * cc - sc * sc, 1e-14)
    power = power.reshape(grid.shape)
    power[(grid < 0.01) | (grid > 20)] = -np.inf
    pick = (np.arange(len(grid)), np.argmax(power, axis=1))
    return grid[pick], power[pick]


def measurements(table):
    t, y, noise = table.T
    ok = np.isfinite(table).all(axis=1) & (noise > 0)
    t, y, noise = t[ok], y[ok], noise[ok]
    require(len(t) >= 40 and np.ptp(t) > 30, "short_curve")
    ix = np.argsort(t, kind="stable")
    t, y, noise = t[ix] - t.min(), y[ix], noise[ix]
    y = np.clip(y, *np.quantile(y, [0.005, 0.995]))
    w = np.maximum(0.03, noise) ** -2
    w /= w.sum()
    y -= y @ w
    require(y.std() > 1e-9, "flat_curve")
    # Coarse peak location only. Refit on the unrounded observing times.
    bins = np.rint(t * 64).astype(int)
    n = 1 << int(4 * bins[-1] + 1).bit_length()
    require(n <= 2**22, "span_overflow")
    step = 64 / n
    amp = np.abs(np.fft.rfft(np.bincount(bins, weights=y * w), n=n))[: int(20 / step) + 1]
    maxima = np.flatnonzero((amp[1:-1] > amp[:-2]) & (amp[1:-1] >= amp[2:])) + 1
    maxima = maxima[maxima * step >= 0.01]
    centers = []
    for j in maxima[np.argsort(-amp[maxima], kind="stable")]:
        if all(abs(j * step - f) > 1 / t[-1] for f in centers):
            centers.append(float(j * step))
        if len(centers) == 5:
            break
    require(len(centers) > 0, "no_peak")
    f, power = refine(t, y, w, centers)
    main = f[power.argmax()]
    additions = [
        v
        for v in (abs(main - SIDEREAL), main + SIDEREAL)
        if 0.01 <= v <= 20 and all(abs(v - other) > 1 / t[-1] for other in f)
    ]
    if additions:
        fa, pa = refine(t, y, w, additions)
        f, power = np.r_[f, fa], np.r_[power, pa]
    # Cyclic adjacent-difference dispersion at the peak and its orbital alternatives.
    freqs = f[np.argsort(-power, kind="stable")]
    phase = np.remainder(freqs[:, None, None] * np.array([1.0, 0.5, 2.0])[None, :, None] * t, 1)
    folded = y[np.argsort(phase, axis=2, kind="stable")]
    dispersion = np.mean((folded - np.roll(folded, 1, axis=2)) ** 2, axis=2) / (2 * y.var())
    skew = np.mean(((y - y.mean()) / y.std()) ** 3)
    return {"observations": len(y), "frequency": freqs.tolist(), "dispersion": dispersion.tolist(), "skew": float(skew)}


def process(item):
    uid, raw = item
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            result = measurements(np.loadtxt(io.BytesIO(raw), ndmin=2))
            json.dumps(result, allow_nan=False)
    except (ValueError, FloatingPointError, OverflowError, IndexError) as exc:
        result = {"failure": type(exc).__name__ + ": " + str(exc)[:160]}
    return uid, result


def prepare(folder, out, workers):
    sky = metadata(folder)
    with tarfile.open(folder / CURVES, mode="r:gz") as archive:
        files = {}
        # Do not unpack paths from this archive.
        for entry in archive:
            require(entry.isfile() and entry.size < 2_000_000 and entry.name.endswith(".dat"), "Unexpected curve")
            uid = int(entry.name[:-4])
            require(uid not in files, "Duplicate photometry")
            files[uid] = archive.extractfile(entry).read()
    split = allocate(sky, set(files))
    ids = memberships(split)
    out.mkdir(mode=0o700)
    write(out / "split.json", split)
    with (
        ProcessPoolExecutor(max_workers=workers) as pool,
        (out / "photometry.jsonl").open("x", encoding="ascii", newline="\n") as fp,
    ):
        for i, result in enumerate(pool.map(process, ((uid, files[uid]) for uid in ids), chunksize=5), 1):
            fp.write(json.dumps(result, sort_keys=True, allow_nan=False) + "\n")
            if i % 256 == 0:
                fp.flush()
                print(f"{i}/{len(ids)}", flush=True)
    write(out / "manifest.json", {k: sha(out / k) for k in ("split.json", "photometry.jsonl")})


def load_observations(out):
    require(
        read(out / "manifest.json") == {k: sha(out / k) for k in ("split.json", "photometry.jsonl")},
        "Changed observations",
    )
    split = read(out / "split.json")
    require(split["inputs"] == PINS, "Unexpected source files")
    ids = memberships(split)
    data = [json.loads(x) for x in (out / "photometry.jsonl").read_bytes().splitlines()]
    require([row[0] for row in data] == ids, "Missing or reordered observations")
    return split["lineages"], dict(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--workers", type=int, default=1, choices=range(1, 9))
    args = parser.parse_args()
    prepare(args.inputs, args.out, args.workers)
