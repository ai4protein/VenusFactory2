"""Freeze a distinct 2021–2025 transfer sample using the unchanged decision study protocol."""
from __future__ import annotations

import argparse
from pathlib import Path

if __package__:
    from . import collect_decisions as study
else:
    import collect_decisions as study

DEST = study.DEST / "transfer"
PRIMARY_SHA = "fdefd3885a7f88ba1e39ab63d37dc5da449f2f73beb1aac6eef22a1cda194303"
PANELS = {
    "C": ["protein_abundance", "protein_sequence", "protein_production"],
    "D": ["recombinant_protein", "membrane_protein", "plasma_protein"],
}
YEARS = range(2021, 2026)


def references(prior_root):
    previous, prior, ids = study.references(prior_root)
    return study.extend(previous, prior, ids, study.DEST, PRIMARY_SHA, 9000)


def collect(prior_root, out):
    study.collect(prior_root, out, groups=PANELS, years=YEARS, exclude=references)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--prior-root", type=Path, required=True)
    cli.add_argument("--out", type=Path, default=DEST)
    args = cli.parse_args()
    collect(args.prior_root, args.out)
