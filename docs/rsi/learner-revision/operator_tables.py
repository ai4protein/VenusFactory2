"""Produce the manuscript-independent numeric appendix from the verified reports."""
from fractions import Fraction as Q
import json

import operator_pilot as op
import operator_readout as rd
import restoration
from operator_rules import MODELS
from refit import HERE,read,require


def show(x):
    return f"{float(Q(x)):.4f}"


def series(rows,key,ages=(1,3,5)):
    return " / ".join(show(rows[i][key]) for i in ages)


def document(log,transfer,judges,restore,sensitivity):
    lines = []
    def paragraph(s):
        lines.extend([s,""])
    def table(header,rows):
        lines.append("| "+" | ".join(header)+" |")
        lines.append("|"+"|".join(["---"]*len(header))+"|")
        for row in rows:
            require(len(header)==len(row),"table width")
            lines.append("| "+" | ".join(map(str,row))+" |")
        lines.append("")
    paragraph("# Operator comparison on previously examined journals")
    paragraph("All results below concern the same development sample. Triples give generations 1, 3 and 5 in order. Scores use Brier basis points. Larger benefits and smaller regret are better. Values are rounded after averaging. The [readout](operator_readout.json) contains unrounded results for every generation.")
    paragraph("## Request allocation")
    paragraph("The three first calls are shared across writing conditions. All remaining calls are charged once. A cell with incomplete accounting reports the known sum and number of missing entries. Cached input and reasoning output are subsets.")
    rows = []
    for arm in ("common",*op.ARMS,"all"):
        slots = {k:v for k,v in log["slots"].items() if arm=="all" or k.endswith("-"+arm)}
        report = op.totals(slots)
        amounts = [str(v["known"])+(f' ({v["unknown"]} missing)' if v["unknown"] else "")
                   for v in report["counters"].values()]
        rows.append([arm,len(slots),sum(report["failures"].values()),*amounts,report["reconnects"]])
    table(["Writing","Calls","Failed","Input","Output","Total","Cached","Reasoning","Reconnects"],rows)
    paragraph("## Replacement history")
    paragraph("R means refuse, W withdraw from trial, A retain and F failed delivery. Each action string covers all five generations. Counts describe changed expressions, changes to at least one coefficient vector or target action on the common ten groups and changes to at least one shadow vote on other sequences. These are counts of generations, not numbers of independent observations.")
    rows = []
    for path,line in sorted(log["paths"].items()):
        events = judges["history"]["paths"][path]["installed"]["changes"]
        rows.append([path,"".join(x["action"] for x in line),
                     *[sum(bool(e[k]) for e in events) for k in ("program","weights","lower","successors")]])
    table(["Sequence","Votes","Expression","Coefficients","Target action","Successor action"],rows)
    paragraph("## Performance of a new learning rule")
    paragraph("Each score averages the three sequences on the same ten groups. The forced final score and the two-period total are improvements over the uncalibrated predictor. The realized increment is the two-period gain over the common target refit. The reference policies use a fixed gate. Weak, main and strong refer to the penalties 0.001, 0.01 and 0.1. A failed delivery uses its incumbent in the submitted series.")
    rows = []
    for control,key in transfer["controls"].items():
        for m in MODELS:
            score = transfer["stats"][key][m]
            rows.append([m,control,*[show(score[k]) for k in ("forced","audit","gain","absolute")]])
    table(["Predictor","Reference","Forced final","Final increment","Realized increment","Two-period total"],rows)
    rows,sources = [],[]
    for mode in rd.MODES:
        for model in MODELS:
            for arm in op.ARMS:
                data = transfer["contrasts"][mode][model]["series"][arm]
                rows.append([model,mode,arm,*[series(data,k) for k in ("forced","gain","absolute")]])
                if arm=="linked":
                    for metric in ("audit","gain"):
                        sources.append([model,mode,metric,*[series(data,metric+"_"+c)
                                                   for c in ("empty","next","previous")]])
    table(["Predictor","Checkpoint","Writing","Forced final","Realized increment","Two-period total"],rows)
    paragraph("The source comparisons keep the target observations fixed. The first column of differences subtracts the benefit when the source changes are suppressed. Each of the remaining differences subtracts a cyclic reassignment from the within-journal product. Audit denotes the forced final benefit and gain the realized increment.")
    table(["Predictor","Linked checkpoint","Measure","Against empty","Against next","Against previous"],sources)
    paragraph("## Holding the successor offers fixed")
    paragraph("The comparison excludes each judge's own writing sequence. It weights the first shared offer once and each of the three later offers by one third per donor generation. Regret is the lost immediate benefit relative to the best action in hindsight. Selection is the subsequent value of installation less the value obtained with the initial judge on identical offers. Both predictors use the same immediate vote.")
    rows = []
    for past in ("history","reset"):
        for mode in rd.MODES:
            for arm in op.ARMS:
                data = judges[past]["means"][mode][arm]
                rows.append([past,mode,arm,*[series(data,k) for k in
                         ("regret","adjusted_selection","title_selection")]])
    table(["Past","Checkpoint","Writing","Regret","Adjusted selection","Title selection"],rows)
    paragraph("## Restoring a displaced parent")
    paragraph("Each row covers three sequences of five slots for one writing condition, including shared initial calls. In the matched analysis the recorded parent is restored at the start of every comparison. Counts below concern only distinct proposals actually installed. The two error counts are premature restoration and failure to restore, scored by the mean follow-up of both predictors. Regret is summed over those installations. Empty subsets have zero total loss and cannot distinguish policies.")
    rows = []
    for policy in restoration.POLICIES:
        for arm in op.ARMS:
            s = restore["totals"]["matched"][policy][arm]["all"]
            v = s["both"]["installed"]
            rows.append([arm,policy,s["installed"],s["restored"],*[v.get(k,0) for k in
                         ("positive","negative","has_prior","changed","wrong_restore","did_not_restore")],
                         show(v.get("regret",0))])
    table(["Writing","Monitor","Installed","Restored","Positive","Negative","Prior","Vote changed vs current","Too soon","Missed","Regret"],rows)
    paragraph("In sequential replay the active version carries forward. The reported levels are mean benefits over the common refit on the second follow-up group, including failed offers and refusals. Each triple here gives all five, generations 2 and 3, then generations 4 and 5. The two predictors share every group.")
    rows = []
    for policy in restoration.POLICIES:
        for arm in op.ARMS:
            items = restore["totals"]["sequential"][policy][arm]
            rows.append([arm,policy,items["all"]["installed"],items["all"]["restored"],
                         *[" / ".join(show(items[t][m]["level"]) for t in ("all","early","late"))
                           for m in MODELS]])
    table(["Writing","Monitor","Installed","Restored","Adjusted levels","Title levels"],rows)
    paragraph("## Sensitivity to writing sequence and journal group")
    paragraph("These comparisons restart lower history at each six-journal group. The table covers linked writing alone. An omission range recalculates the mean after removing one entire sequence or group. The [paired tables](precision.json) also report changes relative to both writing controls. With three writing sequences the ranges describe sensitivity and supply no confidence level.")
    rows = []
    for key,v in sorted(sensitivity["paired"].items()):
        mode,model,step,metric,control = key.split("/")
        if control=="alone":
            rows.append([model,mode,step,metric,show(v["estimate"]),
                         *[" to ".join(map(show,v[k])) for k in ("omit_path","omit_group")]])
    table(["Predictor","Checkpoint","Interval","Benefit","Change","Omit sequence","Omit group"],rows)
    return ("\n".join(lines).rstrip()+"\n").encode()


def render():
    return document(*[json.loads(read(HERE/(name+".json"))) for name in
                      ("operator","operator_readout","successors","restoration","precision")])


if __name__=="__main__":
    target = HERE/"TABLES.md"
    blob = render()
    if target.exists():
        require(read(target)==blob,"existing tables changed")
    else:
        target.open("xb").write(blob)
