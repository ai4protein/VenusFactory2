"""Run a bounded local series. Each invocation of execute makes at most one model call."""
import argparse
import json
from pathlib import Path

from . import engine, notebook


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("topic", choices=list(engine.TOPICS))
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--resume", help="Last completed Agent or Scientist run id")
    p.add_argument("--step", choices=prompts_for_cli(), default="series")
    opt = p.parse_args()
    parent = opt.resume
    folder = opt.out / opt.topic
    if opt.step != "series":
        steps = [opt.step]
    else:
        count = len(notebook._read(folder, parent)["history"]) if parent else 0
        steps = ([] if parent else ["agent"]) + ["scientist"] * (len(engine.SCHEDULE) - count) + ["researcher"]
    for step in steps:
        result = notebook.execute(folder, step, opt.topic, parent)
        print(json.dumps(result, ensure_ascii=False), flush=True)
        if result["status"] != "complete":
            raise SystemExit(1)
        parent = result["id"]
        if step == "researcher":
            (folder / f"{parent}.zip").write_bytes(notebook.bundle(folder, parent))


def prompts_for_cli():
    return ("agent", "scientist", "researcher", "series")


if __name__ == "__main__":
    main()
