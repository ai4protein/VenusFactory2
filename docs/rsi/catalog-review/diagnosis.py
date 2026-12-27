"""Post-lock error attribution at the journal and policy decision levels."""
from collections import Counter

from access import need
from procedure import ARMS, Rule, panel, plain, votes


def milli(value, n):
    return round(float(1000*value/n), 8)


def decompose(t, z, a, b):
    """Amounts in Brier units. Zero regret for ties and hypothetical reversals."""
    zero = t-t
    v = t+max(zero,z)
    loss = dict(missed_entry=(1-a)*max(zero,v)/2,
                bad_entry=a*max(zero,-v)/2,
                bad_rollback=a*(1-b)*max(zero,z)/2,
                bad_retention=a*b*max(zero,-z)/2)
    path = a*(t+b*z)/2
    bound = max(zero,v)/2
    need(bound-path==sum(loss.values()))
    return path, bound, loss


def journal_eval(rule, test):
    totals, counts = Counter(), Counter()
    actions = []
    for decisions in votes(rule,test):
        for v, row in zip(decisions,test.targets,strict=True):
            actions.append((v.entry,v.entry and v.keep))
            path, bound, loss = decompose(row.trial,row.audit,int(v.entry),int(v.keep))
            totals.update(gain=path,bound=bound,**loss)
            counts.update({k:int(x>0) for k,x in loss.items()})
            counts.update(adverse_path=int(path<0),entries=int(v.entry),
                          reversals=int(v.entry and not v.keep),n=1)
    return dict(totals=totals,counts=counts,actions=actions)


def summarize(items):
    n = sum(item["counts"]["n"] for item in items)
    def total(category):
        values = Counter()
        for row in items:
            values.update(row[category])
        return values
    return dict(counts=dict(total("counts")),means={k:milli(v,n) for k,v in total("totals").items()})


def movement(before, after):
    delta = after["totals"]["gain"]-before["totals"]["gain"]
    actions = list(zip(before["actions"],after["actions"],strict=True))
    return dict(gain=milli(delta,len(actions)), changed=sum(l!=r for l,r in actions),
                sign=int(delta>0)-int(delta<0))


def classify(event, outcome, proposal, same, failed):
    if event=="revert":
        return ("harmful_return","neutral_return","helpful_return")[1+outcome["sign"]]
    if event=="revise":
        need(not failed and not same)
        return ("harmful_change","neutral_change","helpful_change")[1+outcome["sign"]]
    need(event=="reject" and not outcome["changed"])
    if failed:
        return "unavailable"
    if same:
        return "repeat"
    return ("avoided_loss","neutral_rejection","missed_change")[1+proposal["sign"]]


def analyse(data, policies, requests, primary):
    """All signs refer to future transfer, never to the original decision's inputs."""
    test = panel(data)
    ledger = {r["case"]:r for r in requests}
    cache = {}
    def assess(rule):
        key = plain(rule)
        if key not in cache:
            cache[key] = journal_eval(Rule(rule),test)
        return cache[key]
    report = {}
    for arm in ARMS:
        generations = [[] for _ in range(4)]
        transitions = []
        for i in range(3):
            init = ledger[f"writer-{i}-g0"]["rule"] or dict(entry=0,keep=0)
            path, = [v for v in policies if v["line"]==i and v["arm"]==arm]
            parent = init
            generations[0].append(assess(parent))
            for g, event in enumerate(path["updates"],1):
                approved, offered = event["active"], event["submitted"]
                parent_score = assess(parent)
                active = assess(approved)
                generations[g].append(active)
                outcome = movement(parent_score,active)
                proposal = movement(parent_score,assess(offered))
                slot = ledger.get(f"writer-{i}-g{g}-{arm}")
                status = slot["status"] if slot else "failed_initial"
                same = offered==parent
                decision = event["decision"]
                kind = classify(decision,outcome,proposal,same,status!="valid")
                transitions.append(dict(line=i,generation=g,decision=decision,delivery=status,
                    same=same,considered=event["considered"],label=kind,
                    active_vs_parent=outcome,submitted_vs_parent=proposal))
                parent = approved
        profiles = [summarize(items) for items in generations]
        for g,profile in enumerate(profiles):
            counts = profile["counts"]
            control = primary["profiles"][arm][g]["warm"]
            need(counts["n"]==9*len(data["rows"]) and counts["entries"]==control["enter"])
            need(counts["reversals"]==control["rollback"])
            need(abs(profile["means"]["gain"]-control["gain"])<=2e-8)
            need(profile["means"]["bound"]==profiles[0]["means"]["bound"])
        report[arm] = dict(generations=profiles,transitions=transitions,
            labels=dict(Counter(r["label"] for r in transitions)))
    return report
