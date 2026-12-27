"""Brier observations and the two score programs proposed by a writer."""
from fractions import Fraction as Q
import sys

from access import ROOT, need, pack
from pilot import errors
from sample import SCORE, SUPPORT, paired

REPO = ROOT.parents[2]
sys.path.insert(0, str(REPO/"src"))
from agent.scientist.evidence_lab.calibrated_review import (
    Observation, Panel, Rule, Series, votes, returns,
)


ARMS = ("aligned","reassigned","unaided")
FIELDS = ("program","hypothesis","falsifier")
NEVER = Rule({"entry":0,"keep":0})
ALWAYS = Rule({"entry":1,"keep":1})
LATEST = Rule({"entry":"u","keep":"trial_delta"})
CUMULATIVE = Rule({"entry":"u","keep":["add","prefix_delta","trial_delta"]})


def case(year, label, index, row):
    need(type(row) is list and len(row)==4 and all(type(k) is int and k in range(4) for k in row))
    initial, trial, audit = (Q(x-y,1200) for x,y in errors(row))
    half = abs(Q(1,4)-Q(row[0]+1,5))/2
    return Observation(f"{year}-{label}-{index}", (initial+half, initial-half), trial, audit)


def panel(block, *, shift=False):
    year = block["year"]
    need(type(year) is int and type(shift) is bool)
    examples = block["calibration"]
    need(len(examples) == SUPPORT == 12)
    items = tuple(case(year,"s",i,r) for i,r in enumerate(examples))
    rows = block["rows"]
    if shift:
        rows = paired(rows,year)
    targets = tuple(case(year,"q",i,r) for i,r in enumerate(rows))
    return Panel(year, tuple(items[j:j+4] for j in range(0,12,4)), targets)


def decode(reply):
    need(set(reply) == set(FIELDS))
    need(all(type(v) is str and v.strip() for v in reply.values()))
    return Rule.parse(reply["program"]).to_data()


def plain(v):
    return pack(v).decode("ascii").strip()


def examples(current, data, move):
    scored = panel(data,shift=move)
    rows = paired(data["rows"],data["year"]) if move else data["rows"]
    cold = votes(current, scored, cold=True)[0]
    warm = votes(current, scored)
    need(len(rows)==len(cold)==SCORE)
    def code(x):
        # Lower case indicates refusal with the forced decision recorded.
        return ("K" if x.keep else "R") if x.entry else ("k" if x.keep else "r")
    annotated = [[*r,code(cold[i])+"".join(code(w[i]) for w in warm)] for i,r in enumerate(rows)]
    return "Calibration (three sequences of four rows) " + plain(data["calibration"]) + (
        "\nTraining rows [k,h0,h1,h2,four votes in cold then support order] " + plain(annotated))


TASK = """Design an offline learning procedure for journal search coverage. Do not use tools or access files.
Return exactly three strings. program must itself be valid compact JSON containing entry and keep score expressions. hypothesis and falsifier must be brief and testable. No extra text.

Each fresh journal has four chronological windows of three papers. k,h0,h1,h2 are counts of title matches in each. Use mean Brier loss per paper. The incumbent predicts p=1/4 and the alternative q=(k+1)/5 for every paper. Let s,t,z be incumbent loss minus alternative loss in windows h0,h1,h2 respectively. Positive favors the alternative. After s, enter if entry score >0. Refusal uses p for both scored windows. Entry uses q for h1, then keeps q for h2 if keep score >0 and rolls back to p otherwise. Always record a forced keep vote after observing t, even on refusals. Votes K and R mean enter and keep or rollback, k and r mean refuse with the corresponding forced vote. No z until both votes close. Mean gain per journal is enter*(t+keep*z)/2. Forced diagnostic gain is keep*z.

Learn how to decide for new journals. Each program can calibrate on the same four completed opportunities in order before scoring new targets independently. The empty state is also evaluated. Seek high calibrated gain, a useful response to new evidence and good cold performance. Out-of-sample approval can adopt either component or both. No test feedback. Prioritize robust simple improvements, with no need to change a correct rule solely for novelty.

Grammar for each expression: a numeric literal in [-8,8] at most six decimal places, a quoted variable, or an array such as ["add","u",["mul","n","avg"]]. Binary operators add sub mul div min max. Unary abs. ["ifpos",test,yes,no] uses strict positivity. Each expression at most 48 nodes (an operator counts as one plus children) and depth 8 including root and leaves. Binary results clip to [-32,32]. Division returns zero if absolute denominator <0.000001. Example valid program text {"entry":"u","keep":"trial_delta"}. No other operators or keys.

Available variables for both decisions: u,d,n,avg,mag,last,rate,under,over. Only keep may also use prefix_delta=s and trial_delta=t in raw Brier units. To compute features, filter prior calibration rows by matching sign of s (>0 vs otherwise), and for keep additionally by matching sign of t. n=count (0..4). For entry each past row's value is (past t + past forced keep * past z)/2 and choice is past entry. For keep its value is past z and choice is past forced keep. These past actions result from replaying your program, even on rejected offers. Define a=s for entry or (2*s+t)/3 for keep. b=abs(p-q)/2. Scale=(abs(a)+b+sum of absolute past values)/(n+1), fallback 1. u=a/scale, d=b/scale and past values divided by scale all clip to [-8,8]. avg, mag, last are mean scaled value, mean absolute and last. rate is mean past binary choice. under averages unchosen positive scaled value (zero otherwise). over averages chosen negative magnitude (zero otherwise). All means use n, with all history features zero for no matches.
"""


def prompt(parent=None, note=None):
    if parent is None:
        return TASK+"Start a new rule using just this specification."
    info = note if note is not None else "No numerical examples are supplied in this round."
    return TASK+"Revise this active rule: "+plain(parent.to_data())+"\n"+info
