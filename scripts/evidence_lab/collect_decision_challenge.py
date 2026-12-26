"""Freeze the 2021–2025 E/F challenge with nine disjoint prior corpora and the same retrieval protocol."""
from __future__ import annotations

import argparse
from pathlib import Path

if __package__:
    from . import collect_decision_transfer as transfer
else:
    import collect_decision_transfer as transfer

DEST = transfer.study.DEST / "challenge"
TRANSFER_SHA = "0c731f8ccb1a108f1846f2f42ca76da559bbea76eb55f76faa55f75a15e1b0da"
PANELS = {
    "E": ["serum_protein", "dietary_protein", "protein_intake"],
    "F": ["protein_homeostasis", "protein_turnover", "protein_metabolism"],
}
YEARS = range(2021, 2026)


def references(prior_root):
    previous, prior, ids = transfer.references(prior_root)
    return transfer.study.extend(previous, prior, ids, transfer.DEST, TRANSFER_SHA, 3000)


def collect(prior_root, out):
    transfer.study.collect(prior_root, out, groups=PANELS, years=YEARS, exclude=references)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--prior-root", type=Path, required=True)
    cli.add_argument("--out", type=Path, default=DEST)
    args = cli.parse_args()
    collect(args.prior_root, args.out)
