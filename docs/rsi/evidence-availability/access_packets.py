"""Generate one sealed collection of messages from previous proposals and teaching journals."""
import sys

import access_writer as writer
import access_schema as schema
import access_contract as contract
import access_charges as charges
import verify_access_writer as second
from availability import HERE, document, home, need, pack, put, read, sha

trials = writer.trials


def teaching(audit):
    evidence = document(trials.RESULT, audit)
    data = document(home()/"teaching.json", evidence["evidence"])
    need(set(data["records"]) == set(trials.ROLES))
    summary, training = trials.evaluate(data["records"])
    need(pack(training) == pack(data))
    need(evidence == dict(protocol=evidence["protocol"], evidence=evidence["evidence"], **summary))
    need(summary["sufficient"] and not summary["unmet"])
    return {role: tuple(map(trials.decode, items)) for role, items in data["records"].items()}


def generate(g, sig, previous, earlier, panels, opening, sizes):
    order = schema.groups(g)
    need(order == writer.schedule(g))
    model = trials.f.fit(panels["fit"])
    trials.peer.verify_fit(panels["fit"], model)
    info = writer.calibration(panels["fit"], model)
    need(info == second.information(panels["fit"]))
    cases = ()
    if g > 1:
        role = f"wave{g-1}"
        need(len(panels[role]) == sizes[role])
        cases = tuple(writer.Episode.make(model, panel, i) for i, panel in enumerate(panels[role]))
    source = schema.histories(earlier, g)
    data, meta, steps = {}, {}, []
    digests = set()
    for batch in order:
        stage = []
        for key in batch:
            _, block, arm, _ = key.split("-")
            history = source[key]
            raw = tuple(writer.p.Rule.parse(v) if v is not None else None for v in history)
            message, details = writer.message(opening, info, cases, int(block), arm, raw)
            second.verify(message, details, opening, info, int(block), arm, history, cases)
            digests.add(schema.validate(message, opening, details, g, arm, sizes, history))
            need(key not in data)
            data[key] = message
            meta[key] = details
            stage.append([key, sha(message.encode("ascii"))])
        steps.append(stage)
    need(len(digests) == 1)
    if g in (1, 2):
        for batch in order:
            need(len({meta[key]["path"] for key in batch}) == 1)
    n = list(map(len, data.values()))
    count = len(set(data.values()))
    need(g != 1 or count == 1)
    obj = dict(generation=g, signature=sig, previous=previous, order=steps, details=meta,
               messages=sha(pack(data)), shortest=min(n), longest=max(n), different=count,
               calibration=digests.pop())
    return data, obj


def run(args):
    need(len(args) == 4 and args[0] in ("--record", "--check") and len(args[1]) == 1 and args[1] in "12345")
    mode, idx, sig, prev = args
    g = int(idx)
    new = mode == "--record"
    if new:
        contract.clear(g)
    protocol = contract.locked(sig)
    need((g == 1) == (prev == "start"))
    prev = None if g == 1 else schema.digest(prev)
    history, _ = charges.earlier(g, sig, prev, protocol)
    panels = teaching(protocol["audit"])
    need({k: len(v) for k, v in panels.items()} == protocol["groups"])
    intro = read(HERE/"writer.md", protocol["inputs"]["files"]["writer.md"]).decode("ascii")
    data, details = generate(g, sig, prev, history, panels, intro, protocol["groups"])
    need(put(contract.packet(g), pack(data), new) == details["messages"])
    result = put(contract.files(g)[0], pack(details), new)
    print("verified prompts", len(data), "different", details["different"],
          "lengths", details["shortest"], details["longest"])
    print("packet", g, result)


if __name__ == "__main__":
    run(sys.argv[1:])
