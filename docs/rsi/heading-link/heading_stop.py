"""Confirm the failed screen using only the early subset and aggregate receipts."""

import json
import os
from pathlib import Path
import sys

import heading_recount as independent
import heading_ties as posthoc

need = independent.require
ROOT = Path(__file__).resolve().parent
PINS = {
    "capacity.json": "212f79560b004b8a8c19cb8ba90c509b5d1c94885a1955de9967c0cfaba607ab",
    "early.json": "4aa34eb25f71f49c9d0a4b56d14343dcd52306cd8971b9e5f2bf6b7e47a4a87d",
    "recount.json": "aeb18ad5ce65d240b069c88f129992b5397a18717e1681f8051d0a2e4034de96",
    "ties.json": "1a2feaeaf026f3255eb52afa7a34808afb3912fa907f060fa0f05e8bdacc2c7c",
    "design.lock": "d97693cb334e6f631aa8e1e4f7a7f60594cf2c37f384c1b6236aac3466995c48",
    "reconstruction.json": "828fe997684180582f7a5a8ba4303b61b6d244cafb933c8e8fe09d47fb695f96",
    "panels.json": "2e3ae9796b5364c28a40d87b16b363a1378330b1d9e170a3d2b84874c2d85e9b",
    "design.json": "6a07a62031f66a896924f3d8f092e0223b46e5e9522ebb38f39d2d828e4a53ff",
}


def prevent(event, args):
    if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
        path = Path(os.path.abspath(os.fsdecode(args[0])))
        if path.is_relative_to(ROOT.parents[3]) and not path.is_relative_to(ROOT.parents[2]):
            raise PermissionError("no private or other study access")


def receipt():
    data = {}
    for f, h in PINS.items():
        p = ROOT / f
        need(p.resolve() == p, "untrusted path")
        b = p.read_bytes()
        need(independent.sha(b) == h, "changed " + f)
        if f in ("capacity.json", "ties.json", "recount.json"):
            data[f] = json.loads(b)
    a = data["recount.json"]
    need(a["capacity_pass"] is False and data["capacity.json"]["qualified"] is False, "screen")
    need(
        a["failed_requirements"]
        == {
            "decision": [],
            "approval": [{"condition": "error_2", "count": 4, "minimum": 8, "unit": "component"}],
        },
        "changed diagnosis",
    )
    need(a["early_openings_verified"] == 2624, "opening count")
    return data


def check():
    data = receipt()
    report = independent.check_early(ROOT.parents[2])
    need(independent.raw(report) == independent.raw(data["recount.json"]), "recount")
    detail = posthoc.run()
    need(independent.raw(detail) == independent.raw(data["ties.json"]), "post hoc check")
    return report["failed_requirements"]


if __name__ == "__main__":
    need(len(sys.argv) == 1, "No arguments expected")
    sys.addaudithook(prevent)
    print("Stopped before authoring", check())
