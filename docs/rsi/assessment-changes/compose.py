"""Construct a round from the frozen development set and verified prior model programs."""
import json
import sys

import editions as e
from editions import need, sha, pack
import admission
import allocation
import reference
import independent
import schedule
import feedback
import edition_oracle as tally
import plan
import consumption


def development(token):
    public = e.document(plan.AUDIT,token)
    data = e.document(e.private()/admission.TRAINING,public["data"])
    dates,roles = allocation.allocation()
    need(admission.assess(dates,roles,data) == public and public["eligible"] is True)
    return dates,roles,data


def prepare(g, dataset):
    dates,roles,data = dataset
    points,outcomes = admission.parse(data,roles)
    fit_rows = [(points[i],outcomes[i]) for i in roles["fit"]]
    info = feedback.information(fit_rows)
    need(info == tally.references(fit_rows))
    model = admission.development_model(roles,points,outcomes)
    library = roles["library"]
    seen = {i:outcomes[i] for i in library}
    pools = {}
    if g > 1:
        for name in sorted({schedule.role(a,g) for a in schedule.arms(g)}):
            trials,truth = [],[]
            for j,i in enumerate(roles[name]):
                episode = reference.make(i,j,dates,library,points,seen,model,forward=False)
                independent.exercise(i,j,dates,library,points,seen,model,episode,forward=False)
                trials.append(episode)
                truth.append(outcomes[i])
            pools[name] = tuple(trials),tuple(truth)
    return info,pools


def load_past(g, previous):
    stored = {}
    for j in range(g-1,1,-1):
        packet,_,record,review = plan.files(j)
        audit = e.document(review,previous)
        evidence = e.document(record,audit["closure"])
        manifest = e.document(packet,evidence["plan"])
        texts = e.document(plan.messages(j),manifest["messages"])
        need(set(texts) == set(manifest["details"]))
        for case,text in texts.items():
            data = json.loads(text.split("\n")[-2])
            need(case not in stored and manifest["details"][case]["report"] == sha(pack(data["report"])))
            stored[case] = data["report"]
        previous = manifest["previous"]
    return stored


def generate(g, signature, previous, earlier, dataset, opening, prior):
    preface,pools = prepare(g,dataset)
    rounds = schedule.groups(g)
    histories = schedule.histories(earlier,g)
    texts,details,order,remember = {},{},[],{}
    calibrations = set()
    for names in rounds:
        jobs = []
        for name in names:
            _,id_text,arm,_ = name.split("-")
            b = int(id_text)
            role = None if g == 1 else schedule.role(arm,g)
            check = {2:"wave1",3:"wave2",4:"wave3",5:"wave4"}.get(g)
            if arm == "swapped":
                check = "wave3" if g == 5 else "wave4"
            need(check == role)
            rows = pools.get(role)
            parents = schedule.predecessors(b,arm,g)
            other,past = tally.ancestry(b,arm,g,prior)
            need(parents == other)
            brief = [feedback.compress(prior[x]) for x in parents[1:] if arm != "withheld"]
            need(past == brief)
            proposals = histories[name]
            parsed = tuple(None if z is None else feedback.p.Rule.parse(z) for z in proposals)
            text,meta,report = feedback.make(opening,preface,rows,b,arm,parsed,brief)
            need(name not in texts)
            need(report == tally.verify(text,meta,opening,preface,b,arm,proposals,past,rows))
            calibrations.add(schedule.validate(text,opening,meta,g,arm,proposals))
            texts[name],details[name],remember[name] = text,meta,report
            jobs.append([name,sha(text.encode("ascii"))])
        order.append(jobs)
    need(len(calibrations) == 1)
    if g == 2:
        need(all(len({details[case]["path"] for case in batch}) == 1 for batch in rounds))
    if g == 4:
        for b in range(schedule.BLOCKS):
            a,c = [schedule.label(b,z,g) for z in ("paired","swapped")]
            need(histories[a] == histories[c] and details[a]["history"] == details[c]["history"])
    sizes = [len(t) for t in texts.values()]
    manifest = dict(generation=g,signature=signature,previous=previous,order=order,details=details,
                    messages=sha(pack(texts)),calibration=calibrations.pop(),different=len(set(texts.values())),
                    shortest=min(sizes),longest=max(sizes))
    return manifest,texts,remember


def run(args):
    need(len(args) == 4 and args[0] in ("--record","--check") and args[1] in tuple("12345"))
    sys.addaudithook(e.offline)
    mode,number,signature,prev = args
    g = int(number)
    new = mode == "--record"
    if new:
        plan.clear(g)
    protocol = plan.locked(signature)
    need((prev == "start") == (g == 1))
    last = None if g == 1 else schedule.digest(prev)
    records,_ = consumption.earlier(g,signature,last,protocol)
    data = development(protocol["audit"])
    opening = plan.opening(protocol)
    saved = load_past(g,last)
    manifest,texts,_ = generate(g,signature,last,records,data,opening,saved)
    need(plan.save(plan.messages(g),texts,new) == manifest["messages"])
    result = plan.save(plan.files(g)[0],manifest,new)
    print("prepared",len(texts),"length",manifest["shortest"],manifest["longest"],
          "distinct",manifest["different"])
    print("packet",g,result)


if __name__ == "__main__":
    run(sys.argv[1:])
