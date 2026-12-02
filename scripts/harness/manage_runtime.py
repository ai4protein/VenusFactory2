#!/usr/bin/env python3
"""Stage, activate, inspect or roll back one project-managed Harness release."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT))
from scripts.bootstrap import harnesses
from scripts.bootstrap.common import Runner
from scripts.bootstrap.system import Environment


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    for command in ('stage', 'activate', 'rollback', 'status'):
        action = sub.add_parser(command)
        action.add_argument('harness', choices=sorted(harnesses.RECIPES))
        action.add_argument('--root', type=Path, default=PROJECT)
        if command in ('stage', 'activate'):
            action.add_argument('version')
        if command == 'stage':
            action.add_argument('--manager', choices=('auto', 'uv', 'conda'), default='auto')
        if command == 'activate':
            action.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    root, name = args.root.resolve(), args.harness
    if args.action == 'stage':
        run = Runner(root, root / 'runtime/local/bootstrap/logs' / f'harness-{name}.log')
        result = harnesses.stage(root, Environment(root, run, args.manager), name, args.version)
    elif args.action == 'activate':
        result = harnesses.activate(root, name, args.version, args.report)
    elif args.action == 'rollback':
        result = harnesses.rollback(root, name)
    else:
        result = harnesses.status(root, name)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
