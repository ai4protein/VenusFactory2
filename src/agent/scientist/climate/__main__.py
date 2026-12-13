"""Learn or apply a local Scientist climate policy, or replay the registered study."""

import argparse
import json
from pathlib import Path

from .session import apply_file, learn_file
from .study import score, seal


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    subs = cli.add_subparsers(dest="action", required=True)
    learn = subs.add_parser("learn", help="Start or extend a local historical climate record")
    learn.add_argument("episode", type=Path)
    learn.add_argument("output", type=Path)
    learn.add_argument("--parent", type=Path)
    learn.add_argument("--checksum")
    use = subs.add_parser("forecast", help="Adapt the policy and predict a fresh climate division")
    use.add_argument("parent", type=Path)
    use.add_argument("checksum")
    use.add_argument("adaptation", type=Path)
    use.add_argument("context", type=Path)
    use.add_argument("output", type=Path)
    for name in ("seal", "score"):
        parser = subs.add_parser(name, help=f"{name.capitalize()} the locked NOAA comparison")
        parser.add_argument("inputs", type=Path)
        parser.add_argument("ledger", type=Path)
        if name == "score":
            parser.add_argument("checksum")
            parser.add_argument("output", type=Path)
    args = cli.parse_args(argv)
    if args.action == "learn":
        print(learn_file(args.episode, args.output, args.parent, args.checksum))
    elif args.action == "forecast":
        print(apply_file(args.parent, args.checksum, args.adaptation, args.context, args.output))
    elif args.action == "seal":
        print(seal(args.inputs, args.ledger))
    else:
        print(json.dumps(score(args.inputs, args.ledger, args.checksum, args.output), indent=2))


if __name__ == "__main__":
    main()
