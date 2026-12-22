"""Seal or evaluate protein literature screening strategies on 2025 citations."""

import argparse
from pathlib import Path

from .scoring import score
from .study import seal


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    for mode in ("seal", "score"):
        p = modes.add_parser(mode)
        p.add_argument("inputs", type=Path)
        p.add_argument("ledger", type=Path)
        if mode == "score":
            p.add_argument("digest")
            p.add_argument("output", type=Path)
    args = parser.parse_args(argv)
    if args.mode == "seal":
        print(seal(args.inputs, args.ledger))
    else:
        score(args.inputs, args.ledger, args.digest, args.output)
        print(args.output / "summary.json")


if __name__ == "__main__":
    main()
