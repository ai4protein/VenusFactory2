"""Prospective allocation and receipt-checked replay of complete strategy lineages."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import secrets

from scripts.evidence_lab import run_feedback_operator as earlier
from scripts.evidence_lab import operator_episodes as panels
from agent.scientist.evidence_lab import lineage as policy

ROOT = earlier.ROOT
BASE = ROOT / "docs/rsi/lineage-study"
PATHS = range(1, 13)
ARMS = ("adaptive", "blind", "fixed", "mixed")
GENERATIONS = range(1, 6)
check, verify, read, digest = earlier.check, earlier.verify, earlier.read, earlier.digest
# G0 is a static historical leader. Equality is refused, so this rule never switches.
INITIAL = dict(generate=[1,0,0,0,0,0,0,0], mass=[100,0,0,0], trial=[0]*8,
               review=[0]*9, gate=policy.BASE_GATE)
LIMIT = 360
TRADE = 36*100


def design():
    index = panels._history()
    # Preserve the earlier prior, calibration and development memberships.
    plan, _, _ = panels.development()
    prior = [policy.rounded(v,plan["denominator"]) for v in plan["totals"]]
    blocks = {p:[[index[y][i] for y, ids in sample.items() for i in ids]
                 for sample in plan["batches"][str(p)]] for p in PATHS}
    return plan, prior, blocks


def description():
    files = [Path(__file__), Path(policy.__file__), Path(panels.__file__),
             Path(earlier.__file__), Path(earlier.runner.__file__),
             Path(earlier.runner.desktop.__file__), BASE/"PROTOCOL.md",
             Path(earlier.runner.desktop.__file__).with_name("accounting.py"),
             Path(policy.__file__).with_name("feedback_attribution.py")]
    return {**earlier.inputs(), **{p.relative_to(ROOT).as_posix():digest(p) for p in files}}


def assess(rule, prior, sample):
    return [policy.replay(rule, prior, group) for group in sample]


def totals(rows):
    return [sum(v[-1] for v in group) for group in rows]


def report(rows):
    stats = {a:dict(n=0, mistakes=0, z=0, loss=0) for a in policy.BRANCHES}
    changes = 0
    for group in rows:
        for incumbent, proposal, _, y, z, a, _ in group:
            changes += proposal != incumbent
            stats[a]["n"] += 1
            stats[a]["mistakes"] += int(z < 0 if a=="A" else z > 0)
            stats[a]["z"] += z
            stats[a]["loss"] += max(0,y,y+z) - {"R":0, "A":y+z, "W":y}[a]
    return dict(shifts=changes, by_action=stats)


def gate_batch(old_gate, new_gate, bank):
    """Evaluate rule changes separately using earlier offers on this batch only.

    Rotate assessment origins within the 16 current groups. Overlapping triples
    are a training objective, never treated as independent observations.
    """
    gains = [0]*16
    actions = {k:[0,0,0,0] for k in policy.BRANCHES}
    for diff in bank:
        check(len(diff)==16, "Incomplete earlier offer")
        for i in range(16):
            values = [diff[(i+j)%16] for j in range(6)]
            a,b,c = values[:2],values[2:4],values[4:]
            prev = policy.gate(old_gate,a,b)
            new = policy.gate(new_gate,a,b)
            y,z = sum(b),sum(c)
            earned = {"R":0,"W":y,"A":y+z}
            row = actions[new]
            row[0] += 1
            row[1] += int(z<0 if new=="A" else z>0)
            row[2] += max(0,y,y+z)-earned[new]
            row[3] += int(new!=prev)
            gains[i] += earned[new]-earned[prev]
    return dict(saving=gains, by_action=actions)


def past_gains(history, prior, batch, cache):
    def vector(rule):
        key = tuple(tuple(rule[k]) for k in ("generate","mass","trial","review"))
        if key not in cache:
            cache[key] = totals(assess(rule, prior, batch))
        return cache[key]
    return [[v-u for u,v in zip(vector(e["before"]),vector(e["proposal"] or e["before"]),strict=True)]
            for e in history]


def _status(error, first, entered, kept):
    return ("failed" if error else "initialize" if first else "A" if kept else "W" if entered else "R")


def transition(parent, proposal, failure, prior, blocks, g, arm, history):
    """Judge search and supervision on different payoffs, with the same acting gate."""
    check(len(blocks)==3 and all(len(b)==16 for b in blocks), "Bad generation")
    check((proposal is None)==bool(failure) and len(history)==g-1, "Inconsistent history")
    proposed = proposal or parent
    spec = parent["gate"] if arm!="fixed" else policy.BASE_GATE
    scores = []
    for j, batch in enumerate(blocks):
        current = assess(parent, prior, batch)
        new = assess(proposed, prior, batch) if proposal else current
        a, b = totals(current), totals(new)
        diff = [v-u for u,v in zip(a,b,strict=True)]
        cache = {tuple(tuple(rule[k]) for k in ("generate","mass","trial","review")):total
                 for rule,total in ((parent,a),(proposed,b))}
        bank = past_gains(history, prior, batch, cache)
        supervision = gate_batch(parent["gate"], proposed["gate"], bank)
        scores.append(dict(before=a, after=b, saving=diff, details=report(new),
                           supervision=supervision))
        if j==0:
            enter = not failure and (g==1 or policy.admit(spec,diff))
            test_gate = not failure and (g==1 or policy.admit(spec,supervision["saving"]))
        if j==1:
            keep = enter and (g==1 or policy.retain(spec,scores[0]["saving"],diff))
            keep_gate = test_gate and (g==1 or policy.retain(
                spec,scores[0]["supervision"]["saving"],supervision["saving"]))
            incumbent = dict(proposed if keep else parent)
            incumbent["gate"] = (proposed if keep_gate else parent)["gate"]
    return dict(before=parent, proposal=proposal, error=failure, gate=spec,
                action=_status(failure,g==1,enter,keep),
                gate_action=_status(failure,g==1,test_gate,keep_gate),
                retained=incumbent, scores=scores)


def diagnostic(event, arm, seed, path, index):
    rows = event["scores"]
    gains = [round(sum(b["saving"])/(16*TRADE),3) for b in rows]
    gate_gains = [round(sum(b["supervision"]["saving"])/(16*4*TRADE*index),3)
                  for b in rows] if index else None
    summary = dict(decision=event["action"], proposal=event["proposal"],
                   saving=gains, changes=sum(q["details"]["shifts"] for q in rows),
                   gate_decision=event["gate_action"], gate_saving=gate_gains)
    if arm!="blind":
        by_action, supervisor = {}, {}
        offset = 0
        if arm=="mixed":
            offset = 1 + sha256(f"{seed}|{path}|{index}".encode()).digest()[0] % 2
        for i,label in enumerate(policy.BRANCHES):
            branch = policy.BRANCHES[(i+offset)%3]
            stats = Counter()
            for row in rows:
                stats.update(row["details"]["by_action"][branch])
            n = stats["n"]
            by_action[label] = [n,stats["mistakes"],round(stats["z"]/(100*n),2) if n else None,
                                round(stats["loss"]/(200*n),2) if n else None]
            n,miss,loss,changed = map(sum,zip(*(r["supervision"]["by_action"][branch] for r in rows)))
            supervisor[label] = [n,miss,round(loss/(4*TRADE*n),3) if n else None,changed]
        summary.update(branch=by_action, gate_branch=supervisor)
    return summary


def question(path, generation, arm, prior, events, seed):
    parent = events[-1]["retained"] if events else INITIAL
    context = dict(path=path, round=generation, prior=prior, current=parent,
                   past=[diagnostic(e,arm,seed,path,j) for j,e in enumerate(events)])
    return INSTRUCTION + json.dumps(context,sort_keys=True,separators=(",",":"))


INSTRUCTION = """Propose an original adaptive algorithm for offline bibliography screening.
Return one JSON object with exactly four nonempty strings hypothesis, rationale, falsifier, program.
Keep the first three concise and scientific. program MUST be a JSON-encoded string of one object
with EXACT keys generate, mass, trial, review, gate. Values are integer arrays. Never write code.
You can revise any part, including how to propose and how to judge this algorithm's own successors.
Each independent session starts on the historical leader among 16 title rankers. There are six
queries with three successive opportunities each. Each opportunity has three disjoint candidate
pools X,Y,Z with observed top-ten citation credits per ranker (basis points). Propose after X.
Maximize mean expected credit on Y and Z. Your weights are percentages for randomly using one
ranker. Scores use exact expectations. Trial uses the candidate on Y. Acceptance A also uses it on
Z and makes it incumbent. Withdrawal W restores the incumbent on Z. Refusal R uses the incumbent
on both. All pools become visible after the decision even when refused.
All coefficients are integers in [-100,100]. generate has 8 coefficients for these ranker features:
historical prior, completed session mean, completed current query mean, last Z in this query, X,
and three learned residuals in order R A W. Use zero for missing histories. Largest linear score
first, ties by larger prior then lower index. mass has 4 NONINCREASING NONNEGATIVE integers
summing to 100 assigned to the top four. E.g. [85,15,0,0]. Do not assume that X generalizes.
Write x,y,z for candidate minus incumbent expected credits on X,Y,Z in basis points. A past
mistake is R or W with z>0, or A with z<0. For each action its residual vector is the sum of
(Z-X) over past mistakes for that action divided by (2 + count of ALL occurrences of that action).
Its calibration signal is the signed sum of z over those mistakes divided by the same denominator.
Session memory spans all six queries and resets between sessions.
trial has 8 coefficients applied to differences of prior, session mean, query mean, then x,
then calibration signals R,A,W, then constant 100 bp. A strictly positive dot product permits
trial. review has 9 coefficients for the same features with y inserted immediately AFTER x.
Positive means continue, else withdraw. Allow actual changes when justified.
gate is [u,w,v], w in [0,100]. It judges later proposals to replace your own rule using gain
vectors on new batches of 16 sessions. Require mean(A)>u/100 times its mean absolute deviation to
try on B. Then require w*mean(A)+(100-w)*mean(B)>v/100 times the similarly weighted deviations
to keep it on C. Gate parameters apply only after installation. A negative threshold tolerates loss.
G1 is installed directly. In later rounds, your four portfolio and decision vectors form one
component. Your gate is judged separately on how well it chooses among previously proposed
programs on the new data. A rule can change either component or both. Both use the incumbent gate
before C, except that a comparator can apply a fixed gate. Evidence is from different
batches each round. History contains the offered program and action, A,B,C mean gain in bp,
number of distinct-from-incumbent portfolios across 864 opportunities, and, when supplied,
per-action [count, mistakes, mean z in bp, mean feasible regret per period in bp] for that offer.
gate_saving is the mean per-period benefit from your proposed gate relative to the inherited
one on earlier offers. gate_branch lists count, terminal mistakes, mean regret per period (bp)
and decisions changed by the offered gate per branch. No offers are available for it at G1.
The initial placeholder never changes ranker. Do not rely on a specific ranker retaining its
advantage. No external facts, documents, code or tools. State follows.
"""


def seed_order(seed, g):
    return sorted(((p,a) for p in PATHS for a in ARMS),key=lambda pa:sha256(
        f"vf-lineage-v1|{seed}|{g}|{pa[0]}|{pa[1]}".encode()).digest())


def requests(seed, g, prior, histories):
    by_prompt, links = {}, {}
    for p,a in seed_order(seed,g):
        key = f"{p}-{a}"
        text = question(p,g,a,prior,histories[key],seed)
        slot = by_prompt.setdefault(text, f"g{g}-p{p:02}-{a}")
        links[key] = slot
    return {v:k for k,v in by_prompt.items()},links


def answer(path, slot, prompt, complete):
    if path.exists():
        row = read(path)
    else:
        check(complete is not None,"Missing receipt "+slot)
        row = earlier.runner.invoke(path,slot,prompt,complete)
    check(row["id"]==slot and row["prompt"]==prompt and
          row["prompt_sha256"]==sha256(prompt.encode()).hexdigest(), "Prompt mismatch")
    check((row["requested"],row["effort"])==("gpt-6.3-astra","ultra"), "Profile changed")
    raw = row.get("raw")
    if type(raw) is str:
        check(row.get("answer_sha256")==sha256(raw.encode()).hexdigest(), "Reply mismatch")
        check(len(raw)<=8000 or row.get("error")=="oversize_response", "Invalid oversize receipt")
    keys = ("input_tokens","output_tokens","total_tokens","cached_input_tokens","reasoning_output_tokens")
    for k in keys:
        check(row.get(k) is None or type(row[k]) is int and row[k]>=0, "Invalid usage")
    i,o,n,c,r = [row.get(k) for k in keys]
    check(n==(None if i is None or o is None else i+o) and
          (i is None or c is None or c<=i) and (o is None or r is None or r<=o),"Inconsistent usage")
    usage = {k:row.get(k) for k in (*keys,"actual_model","cost_usd","seconds","https_retry","reconnections","version")}
    error = row.get("error")
    program = None
    if not error:
        check(row.get("exit")==0 and isinstance(raw,str), "Unreported delivery failure")
        try:
            program = policy.parse(raw)
        except (TypeError,ValueError,RecursionError):
            error = "invalid_program"
    return program,error,dict(usage,error=error)


def register():
    check(not any((BASE/k).exists() for k in ("slots.json","calls","decisions.json","locked.json","panel.json")),
          "Already started")
    plan,prior,_ = design()
    config = dict(seed=secrets.token_hex(32), inputs=description(), prior=prior, plan=plan, workers=6,
                  requested="gpt-6.3-astra",effort="ultra",timeout=LIMIT,max_chars=8000,
                  utc=datetime.now(timezone.utc).isoformat())
    verify(BASE/"slots.json",earlier.serial(config),create=True)
    print("Registered",digest(BASE/"slots.json"),flush=True)


def collect(complete=None, base=BASE):
    live = complete is not None
    slots = read(base/"slots.json")
    seed = slots["seed"]
    check(type(seed) is str and len(seed)==64 and bytes.fromhex(seed).hex()==seed, "Invalid seed")
    plan,prior,blocks = design()
    check(slots["inputs"]==description() and slots["prior"]==prior and slots["plan"]==earlier.serial(plan)
          and [slots[k] for k in ("workers","requested","effort","timeout","max_chars")] ==
          [6,"gpt-6.3-astra","ultra",LIMIT,8000], "Changed allocation")
    folder = base/"calls"
    if live:
        check(not any((base/k).exists() for k in ("locked.json","panel.json","frozen.json","summary.json")),"Closed")
        folder.mkdir(exist_ok=True)
    check(folder.is_dir() and not folder.is_symlink() and all(p.is_file() and not p.is_symlink()
          and p.suffix==".json" for p in folder.iterdir()),"Ambiguous or missing receipts")
    present = {p.stem for p in folder.iterdir()}
    histories = {f"{p}-{a}":[] for p in PATHS for a in ARMS}
    usage, assignments = {}, []
    for g in GENERATIONS:
        prompts, links = requests(seed,g,prior,histories)
        assigned = list(prompts)
        assignments.append(assigned)
        seen = present.intersection(assigned)
        present -= seen
        check(not present or len(seen)==len(assigned),"Incomplete preceding generation")
        responses = {}
        for j in range(0,len(assigned),6):
            wave = assigned[j:j+6]
            check(not any(s in seen for s in assigned[j+6:]) or all(s in seen for s in wave),
                  "Incomplete preceding wave")
            with ThreadPoolExecutor(max_workers=6) as pool:
                jobs = {k:pool.submit(answer,folder/(k+".json"),k,prompts[k],complete) for k in wave}
                for slot,job in jobs.items():
                    responses[slot]=job.result()
                    usage[slot]=responses[slot][2]
            if live:
                print("G",g,j+len(wave),"/",len(assigned),"physical",len(usage),
                      "errors",sum(bool(u["error"]) for u in usage.values()),flush=True)
        check(any(r[0] is not None for r in responses.values()),"Entire generation failed. Preserve all receipts.")
        for p in PATHS:
            for a in ARMS:
                k=f"{p}-{a}"
                events=histories[k]
                parent=events[-1]["retained"] if events else INITIAL
                slot=links[k]
                proposal,err,_=responses[slot]
                step=transition(parent,proposal,err,prior,blocks[p][3*g-3:3*g],g,a,events)
                events.append(dict(step,slot=slot))
        print("Generation",g,dict(Counter(h[-1]["action"] for h in histories.values())),
              "tokens",sum(u["total_tokens"] or 0 for u in usage.values()),flush=True)
    check(not present and {p.name for p in folder.iterdir()}=={k+".json" for k in usage},"Unexpected receipt")
    check(slots["inputs"]==description(), "Collector changed")
    ledger=dict(histories=histories,usage=usage,assignments=assignments)
    verify(base/"decisions.json",ledger,create=live)
    lock={p.relative_to(base).as_posix():digest(p) for p in
          [base/"slots.json",base/"decisions.json",*sorted(folder.iterdir())]}
    verify(base/"locked.json",lock,create=live)
    return ledger


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    task=parser.add_mutually_exclusive_group()
    task.add_argument("--register",action="store_true")
    task.add_argument("--collect",action="store_true")
    args=parser.parse_args()
    if args.register:
        register()
    else:
        if args.collect:
            check(all(os.getenv(k,"local").strip().lower()=="local"
                      for k in ("WEBUI_V2_MODE","VENUSFACTORY_RUNTIME_MODE"))
                  and os.getenv("CODEX_APP_RUNTIME_CLI_PATH"),"Local desktop only")
        collect(earlier.runner.desktop.request if args.collect else None)
