"""Reproduce the recorded study with Python 3.12+ and no service calls."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path

import contrasts
import meter
import transfer
import trial
from rounds import HERE, LIB, ARMS, Program, need, get, pack, sha, matrices, save
import validate_effects
import writer


def source_pin():
    paths = [HERE/n for n in (
        "bundle.txt", "SCORING.md", "IDENTIFICATION.md", "independent.py", "meter.py", "delayed_check.py",
        "trial.py", "alarm.py", "mixing.py", "contrasts.py", "evaluate.py", "validate_effects.py")]
    paths += [HERE.parent/n for n in ("curation-choice/corpus.py", "curation-choice/sources.json")]
    paths += [HERE.parent/n for n in writer.adapter.PINS]
    paths.append(LIB/"agent/scientist/evidence_lab/active_cli.py")
    return sha(pack({p.relative_to(HERE.parents[2]).as_posix():sha(p.read_bytes())
                     for p in paths} | {"development":writer.pin()}))


def projection(folder, digest):
    refs = get(folder/"transfer.lock", digest)
    need(refs["archive"] == transfer.PIN)
    records = (folder/"transfer.jsonl").read_bytes()
    need(sha(records) == refs["events"])
    start, end = map(json.loads, records.splitlines())
    need(start == dict(source="bc6", state="begin"))
    need(end["source"] == "bc6" and end["state"] == "received" and end["checksum"] == transfer.PIN)
    flow = get(folder/"flow.json", refs["flow"])
    need(flow["archive"] == transfer.PIN and flow["episodes"] == 32)
    need(flow["pools_per_episode"] == dict(support=10, target=4))
    need(flow["allocated"] == dict(fit=1024, support=2560, target=1024))
    need(flow["documents"] == dict(training=4082, test=1427))
    need(flow["order"] == "vf-transfer-2/")
    need(0 < flow["positives"]["fit"] < 1024)
    data = get(folder/"transfer.json", refs["panel"])
    need(set(data) == {"support", "target"})
    for section, split in (("target", "test"), ("support", "training")):
        groups = data[section]
        need(len(groups) == 32)
        width = flow["pools_per_episode"][section]
        need(all(len(matrices(row)) == width for row in groups))
        labels = [r[6] for group in groups for pool in group for r in pool]
        need(all(type(y) is int and y in (0,1) for y in labels))
        need(sum(labels) == flow["positives"][section])
        kept = flow["retained"][split]
        need(sum(flow["removed"][split].values()) + kept == flow["documents"][split])
        unused = flow["unused"][section]
        need(unused >= 0 and len(labels)+unused+1024*(section=="support") == kept)
        need(flow["capacity"][section] == 32 + unused//(8*width))
    return data


def changes(policies):
    """Syntactic revisions and references to delayed costs. No causal interpretation."""
    def contains(expr, name):
        if type(expr) is list:
            return any(contains(item, name) for item in expr[1:])
        return expr == name

    revisions = []
    for path in policies:
        steps = []
        programs = path["programs"]
        for i in range(1,5):
            prior, now = map(Program, programs[i-1:i+1])
            code = now.export()
            altered = [k for k in code if prior.export()[k] != code[k]]
            uses = {k:[name for name in "efw" if contains(code[k], name)]
                    for k in ("edit", "gate")}
            steps.append(dict(changed=altered, references=uses, status=path["status"][i-1]))
        revisions.append(dict(line=path["line"], arm=path["arm"], steps=steps))
    need(len(revisions) == 3*len(ARMS))
    return revisions


def replay(inputs, policies, workers):
    def jobs():
        for i, (support, target) in enumerate(zip(inputs["support"], inputs["target"], strict=True)):
            yield i, support, target, policies
    need(1 <= workers <= 12)
    if workers == 1:
        return [trial.evaluate_episode(*args) for args in jobs()]
    with ProcessPoolExecutor(max_workers=workers) as executor:
        futures = [executor.submit(trial.evaluate_episode, *args) for args in jobs()]
        return [future.result() for future in futures]


def evaluate(refs, folder, workers):
    need(refs["methods"] == source_pin())
    policies, usage = meter.authenticate(HERE, refs["programs"])
    inputs = projection(folder, refs["transfer"])
    episodes = replay(inputs, policies, workers)
    results = contrasts.summarize(episodes, usage)
    results["revisions"] = changes(policies)
    # Check the serialized form. Independent validation must survive disk round trips.
    validate_effects.validate(json.loads(pack(episodes)), json.loads(pack(results)))
    need(source_pin() == refs["methods"])
    outputs = {"outcomes%d.json" % j:episodes[8*j:8*j+8] for j in range(4)}
    outputs["results.json"] = results
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=4)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--pin", action="store_true", help="Display the evaluation method digest.")
    options.add_argument("--save", nargs=5, metavar=("METHODS", "PROGRAMS", "TRANSFER", "INPUT", "NEW"))
    args = parser.parse_args()
    if args.pin:
        print(source_pin())
        return
    if args.save:
        methods, programs, transfer_id, folder, directory = args.save
        refs = dict(methods=methods, programs=programs, transfer=transfer_id)
        folder = Path(folder).resolve()
        out = Path(directory).resolve()
        need(not out.exists() and HERE.parents[2] not in (out, *out.parents))
    else:
        folder = HERE
        frozen = (HERE/"score.lock").read_bytes()
        refs = json.loads(frozen)
    outputs = evaluate(refs, folder, args.workers)
    digests = {key:sha(pack(value)) for key, value in outputs.items()}
    if args.save:
        out.mkdir()
        for key, value in outputs.items():
            need(save(out/key, value) == digests[key])
        pin = save(out/"score.lock", dict(refs, outputs=digests))
    else:
        need(digests == refs["outputs"])
        for key in outputs:
            need(sha((HERE/key).read_bytes()) == digests[key])
        pin = sha(frozen)
    print("Checks", outputs["results.json"]["passed"])
    print(pin)


if __name__ == "__main__":
    main()
