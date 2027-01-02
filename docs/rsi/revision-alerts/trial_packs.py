"""Use a dated development wave once. Verify history, reports and examples before release."""
import json
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from source import require, sha, encoded
from study_runtime import editions as e, feedback, audit_policy as p, edition_oracle as oracle
import baselines
import routing
import prompt_rules
import matched_values
import crosschecks


def generate(g, signature, previous, earlier, material, opening, prior):
    fitting, waves, _ = material
    fit = feedback.information(fitting)
    require(fit == crosschecks.calibration(fitting))
    order = routing.groups(g)
    labels = routing.histories(earlier, g)
    sequences, texts, details, grades = [], {}, {}, {}
    fit_pins = set()
    for group in order:
        batch = []
        for case in group:
            block, arm, stage = routing.decode(case)
            require(g == stage and case not in texts)
            parents = routing.predecessors(block, arm, g)
            require(parents == [f"alert36-{block:02}-{'shared' if j == 1 else arm}-{j}" for j in range(1, g)])
            old = [feedback.compress(prior[k]) for k in parents[1:] if arm != "withheld"]
            expected = [oracle.abbreviate(prior[k]) for k in parents[1:] if arm != "withheld"]
            require(old == expected)
            history = labels[case]
            rules = tuple(p.Rule.parse(x) if x is not None else None for x in history)
            wave = None if g == 1 else waves[g-2]
            text, meta, summary = matched_values.prepare(opening, fit, wave, block, arm, rules, old)
            result = crosschecks.confirm(text, meta, opening, fit, block, arm, history, expected, wave)
            require(result == summary)
            fit_pins.add(prompt_rules.validate(text, opening, meta, g, arm, history))
            texts[case], details[case], grades[case] = text, meta, summary
            batch.append([case, sha(text.encode("ascii"))])
        sequences.append(batch)
    require(len(fit_pins) == 1)
    if g == 2:
        for b in range(routing.BLOCKS):
            cols = [details[routing.label(b, a, g)] for a in routing.ARMS]
            for field in ("path", "replay"):
                require(len({col[field] for col in cols}) == 1)
            require(cols[0]["report"] == cols[1]["report"])
    sizes = list(map(len, texts.values()))
    meta = dict(generation=g, signature=signature, previous=previous, order=sequences, details=details,
                messages=sha(encoded(texts)), calibration=fit_pins.pop(), different=len(set(texts.values())),
                shortest=min(sizes), longest=max(sizes))
    return meta, texts, grades


def load_past(plan, g, previous):
    result = {}
    for j in range(g-1, 1, -1):
        packet, _, record, review = plan.files(j)
        audit = e.document(review, previous)
        evidence = e.document(record, audit["closure"])
        manifest = e.document(packet, evidence["plan"])
        texts = e.document(plan.messages(j), manifest["messages"])
        require(set(texts) == set(manifest["details"]))
        for case, text in texts.items():
            body = json.loads(text.split("\n")[-2])
            require(case not in result and manifest["details"][case]["report"] == sha(encoded(body["report"])))
            result[case] = body["report"]
        previous = manifest["previous"]
    return result


def run(args):
    import alert_protocol as release
    import usage

    require(len(args) == 4 and args[0] in ("--record", "--check") and args[1] in tuple("12345"))
    sys.addaudithook(e.offline)
    mode, number, signature, prev = args
    g = int(number)
    create = mode == "--record"
    if create:
        release.clear(g)
    protocol = release.locked(signature)
    require((prev == "start") == (g == 1))
    last = None if g == 1 else routing.digest(prev)
    records, _ = usage.earlier(g, signature, last, protocol)
    audit, study = baselines.develop(release.home(), protocol["partition"])
    require(sha(encoded(audit)) == protocol["admission"] and audit["admitted"] and study is not None)
    past = load_past(release, g, last)
    ready = generate(g, signature, last, records, study, release.opening(protocol), past)
    manifest, texts, _ = ready
    require(release.save(release.messages(g), texts, create) == manifest["messages"])
    result = release.save(release.files(g)[0], manifest, create)
    print("prepared", len(texts), "length", manifest["shortest"], manifest["longest"],
          "distinct", manifest["different"])
    print("packet", g, result)


if __name__ == "__main__":
    run(sys.argv[1:])
