"""Issue an immutable numerical packet once, using the previously restricted local client."""
import os
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from source import AREA
from study_runtime import editions as e
from editions import need, document, pack, sha
import routing as schedule
import prompt_rules
import alert_protocol as plan
import usage as consumption
# The historical client temporarily prepends several study directories. Do not
# leave them shadowing the current intake module in a combined simulation.
_before_client = sys.path.copy()
try:
    from access_dispatch import api, client, h, limited, complete, deliver
finally:
    sys.path[:] = _before_client
need(e.ROOT.is_relative_to(client.a.BASE))


class Round(api.Round):
    def __init__(self, g, manifest, messages, opening, earlier):
        need(g == manifest["generation"] and manifest["messages"] == sha(pack(messages)))
        order = schedule.groups(g)
        need([[k for k,_ in row] for row in manifest["order"]] == order)
        need(set(messages) == set(manifest["details"]) == {k for trio in order for k in trio})
        need(manifest["shortest"] == min(map(len,messages.values())))
        need(manifest["longest"] == max(map(len,messages.values())))
        need(manifest["different"] == len(set(messages.values())))
        need(g != 1 or manifest["different"] == 1)
        previous = schedule.histories(earlier,g)
        self.jobs,self.index = [],0
        for group in manifest["order"]:
            trio = []
            for name,digest in group:
                text,meta = messages[name],manifest["details"][name]
                need(sha(text.encode()) == digest)
                checksum = prompt_rules.validate(text,opening,meta,g,name.split("-")[2],previous[name])
                need(checksum == manifest["calibration"])
                trio.append((api.Slot(name),text))
            self.jobs.append(tuple(trio))

    def next(self):
        need(0 <= self.index < len(self.jobs))
        return self.jobs[self.index]


class Gate(api.Gate):
    def __init__(self, meter, g, directory):
        limited.RestrictedGate.__init__(self,meter)
        self.directory = directory
        self.groups = schedule.groups(g)
        self.counter = 0

    def start_batch(self, cases):
        need(0 <= self.counter < len(self.groups) and self.turns == self.counter*3)
        super().start_batch(cases)


def collect(g,state,key,meter,directory,settings):
    """Reopen the private receipts and project only numeric answers and usage information."""
    events = h.lines(directory/h.EVENTS)
    groups = schedule.groups(g)
    need(len(events) == len(groups)*2 and state.index == 0)
    rows = []
    permitted = {directory/"run.lock",directory/h.EVENTS}
    for j,trio in enumerate(groups):
        start,end = events[2*j:2*j+2]
        replies = [api.recover(meter,directory,item) for item in state.next()]
        need(end["started"] == sorted(trio))
        h.reconcile(state,start,end,replies,key,settings["executable"])
        complete(replies)
        for row in replies:
            api.verify_usage.assignment(row,settings)
            permitted.add(directory/(row["case"]+".json"))
        rows.extend(replies)
    need(permitted == set(directory.iterdir()) and state.index == len(groups))
    need(len({r["receipt"] for r in rows}) == len(rows))
    arms = {a:h.total([r for r in rows if r["case"].split("-")[2] == a]) for a in schedule.arms(g)}
    need(all(part["n"] == schedule.BLOCKS for part in arms.values()))
    public = dict(generation=g,responses=rows,events=events,charges=dict(all=h.total(rows),arm=arms))
    proof = dict(generation=g,plan=key,records=sha(pack(public)),arguments=limited.STAMP,
                 ledger=sha(e.read(directory/h.EVENTS)))
    return public,proof


def restrict(directory, inputs, outputs, gate):
    area = plan.home()
    need(directory.parent == area and directory in {plan.root(g) for g in schedule.ROUNDS})
    policy = h.boundary(inputs,outputs,directory,gate.process if gate else None,root=area)
    sys.addaudithook(policy)
    hidden = ["teaching.local", "roster.local", "support.local", "targets.local", "admission.json",
              "partitions.json", "eligibility.json", "previous-elife.local", "previous-scifact.local",
              "pages/complete.json"]
    for file in [*(area/k for k in hidden), AREA/"admission.json", e.HERE/"charges_g1.json",
                 e.OLDER/"charges_g1.json", area.parent/"editorial-measure32"/"xml.git"/"HEAD"]:
        try:
            policy("open",(str(file),"r",os.O_RDONLY))
        except PermissionError:
            continue
        raise RuntimeError("unapproved input visible")
    try:
        with (area/"unlisted.synthetic").open("rb"):
            raise RuntimeError("unlisted file")
    except PermissionError:
        return


def run(args):
    need(__debug__ and len(args) == 3 and args[0] in ("--ready","--dispatch","--record","--check"))
    need(args[1] in tuple("12345"))
    mode,g,key = args[0],int(args[1]),schedule.digest(args[2])
    packet,out,proof,verification = plan.files(g)
    manifest = document(packet,key)
    sig = manifest["signature"]
    protocol = plan.locked(sig)
    need(manifest["generation"] == g and protocol["inputs"]["restricted"] == limited.STAMP)
    need(protocol["order"][g-1] == schedule.groups(g))
    prior,_ = consumption.earlier(g,sig,manifest["previous"],protocol)
    settings = consumption.runtime(protocol)
    h.previous.setup(settings)
    need(settings["executable"] == limited.first.BINARY)
    new = mode in ("--ready","--dispatch")
    directory = client.a.plain(plan.root(g))
    prompts = plan.messages(g)
    allowed = [prompts,AREA/"writer.md",h.PROBE,*client.DEPS]
    if new:
        client.a.clear((directory,out,proof,verification,AREA/"prediction.lock"))
        if g < 5:
            plan.clear(g+1)
    elif mode == "--record":
        client.a.clear((out,proof,verification))
    else:
        allowed.extend((out,proof))
    meter = client.runtime()
    gate = Gate(meter,g,directory) if new else None
    restrict(directory,allowed,(out,proof) if mode == "--record" else (),gate)
    opening = plan.opening(protocol)
    state = Round(g,manifest,document(prompts,manifest["messages"]),opening,prior)
    if new:
        need(client.binary(Path(gate.exe)) == settings["executable"])
        need(gate.probe() == dict(settings,arguments=list(limited.COMMAND)) and gate.turns == 0)
        print("verified",g,len(state.jobs)*3,"unissued",limited.STAMP,flush=True)
        if mode == "--ready":
            return
        directory.mkdir(mode=0o700)
    need(directory.is_dir() and directory.resolve() == directory)
    if not new:
        need((directory/"run.lock").is_file())
    with h.exclusive(directory/"run.lock"):
        if new:
            deliver(state,key,meter,gate,settings["executable"])
        else:
            payload,receipt = collect(g,state,key,meter,directory,settings)
            plan.save(out,payload,mode == "--record")
            print("closed",g,plan.save(proof,receipt,mode == "--record"))


if __name__ == "__main__":
    run(sys.argv[1:])
