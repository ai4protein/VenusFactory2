"""Run the registered screen once, then verify all outputs without overwriting."""

import sys

from effects import summarize
from experiment import HERE, TASKS, check, hashed, pack, sources, train, analyze


def commit(name, content, create):
    path = HERE/name
    if create:
        with path.open("xb") as file:
            file.write(content)
    check(path.read_bytes() == content)
    return hashed(content)


def inputs():
    root = HERE.parents[2]
    paths = [p for p in HERE.iterdir() if p.suffix == ".py" and p.name in
             ("experiment.py", "oracle.py", "effects.py", "check_screen.py", "evaluate.py")]
    paths += [HERE/"PROTOCOL.md", HERE/"bundle.txt"]
    paths += [root/"src/agent/scientist/evidence_lab"/name for name in
              ("reading_editor.py", "ranking_duel.py")]
    check(len(paths) == 9)
    return {p.relative_to(root).as_posix():hashed(p.read_bytes()) for p in paths}


def study(create=False):
    lock = inputs()
    outputs = {}
    summaries = {}
    for task in TASKS:
        data = sources(task)
        learned = train(data)
        group = []
        for i in range(8):
            stream = analyze(task, data, learned, i)
            name = f"{task}{i}.json"
            outputs[name] = commit(name, pack(stream), create)
            group.append(stream)
        summary = summarize(group)
        summaries[task] = summary
        print(task, summary["criteria"])
        for name in ("paid", "terminal"):
            report = summary[name]
            print(name, list(map(sum, report["series"]["full"])), sum(report["den"]),
                  report["best"], sum(report["comparisons"]["direct"]))
    outputs["summary.json"] = commit("summary.json", pack(summaries), create)
    check(inputs() == lock)
    print(commit("screen.lock", pack(dict(code=lock, results=outputs)), create))


if __name__ == "__main__":
    check(sys.argv[1:] in ([], ["--create"]))
    study(bool(sys.argv[1:]))
