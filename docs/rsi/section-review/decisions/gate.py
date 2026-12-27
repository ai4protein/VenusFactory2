"""A pair of bounded numerical decisions. No model or network imports."""
from collections import Counter
import re

SYMBOLS="oupdetbclvwx"
PATTERN=re.compile("[+-][0-9]{2}["+SYMBOLS+"]{3}")
ACTIONS=("install","reject","rollback","retain","forced_back","forced_keep")
EVIDENCE=("up","down","tied_better","tied_same","tied_worse")
PAD="+00ooo"


def need(ok):
    if not ok:
        raise ValueError("Invalid case")


def parse(raw):
    need(type(raw) is str and 6<=len(raw)<=83)
    terms=raw.split(" ")
    need(1<=len(terms)<=12 and all(PATTERN.fullmatch(t) for t in terms))
    return " ".join(terms+[PAD]*(12-len(terms)))


def policy(install,restore):
    return (parse(install),parse(restore))


BASELINES={"never":policy(PAD,PAD),"always":policy("+01ooo",PAD),
           "latest":policy("+01uoo","+01uoo"),"proxy":policy("+01poo","+01poo"),
           "cumulative":policy("+01uoo","+01coo")}


def sign(v):
    return int(v>0)-int(v<0)


def validate(window):
    need(len(window)==2)
    for method in window:
        need(len(method)==3 and all(type(v) is int for v in method))
        correct,empty,loss=method
        need(0<=correct<=2 and 0<=empty<=2 and 0<=loss<=2*10**12)


def metrics(window,current):
    validate(window)
    need(type(current) is int and current in (0,1))
    a,b=window[current],window[1-current]
    return b[0]-a[0],a[2]-b[2],b[1]-a[1],a[0]


def indicators(visible,current):
    need(len(visible) in (1,2))
    u,loss,d,x=metrics(visible[-1],current)
    v,prior,_,_=metrics(visible[0],current) if len(visible)==2 else (0,0,0,0)
    p=sign(loss)
    return dict(o=1,u=u,p=p,d=d,e=p*int(abs(loss)>=200000000000),t=int(u==0),
                b=int(u*p<0),c=u+v,l=sign(loss+prior),v=v,w=sign(prior),x=x)


def choice(expr,visible,current):
    f=indicators(visible,current)
    total=sum(int(term[:3])*f[term[3]]*f[term[4]]*f[term[5]] for term in expr.split())
    kind=("up" if f["u"]>0 else "down" if f["u"]<0 else
          "tied_better" if f["p"]>0 else "tied_worse" if f["p"]<0 else "tied_same")
    return total>0,kind


def decisions(rule,windows,initial):
    need(len(windows)==3)
    alternate=1-initial
    install,basis=choice(rule[0],windows[:1],initial)
    restore,observation=choice(rule[1],windows[:2],alternate)
    first=alternate if install else initial
    common=initial if restore else alternate
    last=common if install else initial
    return (first,last,common),(
        ("install" if install else "reject",basis),
        (("rollback" if restore else "retain") if install else None,observation),
        ("forced_back" if restore else "forced_keep",observation))


def events(block,rule,rotate=False):
    # A row is a journal. Inside are three proposals, each on three windows.
    n=len(block)
    need(n>0 and (not rotate or n>1))
    need(type(rule) in (tuple,list) and len(rule)==2 and all(parse(x)==x for x in rule))
    for j,row in enumerate(block):
        source=(j+n//2)%n if rotate else j
        need(len(row)==3)
        for k,windows in enumerate(row):
            for initial in (0,1):
                chosen,actions=decisions(rule,windows,initial)
                for step,(selected,(action,why)) in enumerate(zip(chosen,actions,strict=True)):
                    outcome=block[source][k][1 if step==0 else 2]
                    validate(outcome)
                    points=outcome[selected][0]
                    gap=points-outcome[1-selected][0]
                    yield j,k,initial,step,selected,action,why,points,gap


def feedback(block,rule,rotate):
    counts=Counter()
    for _,_,_,_,_,action,evidence,_,gain in events(block,rule,rotate):
        if action:
            counts[action,evidence,sign(gain)]+=1
            counts[action,evidence,"net"]+=gain
    lines=[]
    for action in ACTIONS:
        for reason in EVIDENCE:
            values=[counts[action,reason,v] for v in (1,-1,0,"net")]
            need(max(abs(q) for q in values)<100000)
            lines.append(f"{action:11} {reason:11} "+" ".join(f"{v:+06d}" for v in values))
    return "\n".join(lines)


TASK="""You design a committee that accepts or rejects revisions to an anonymous document navigation program and decides when to roll back. Use no tools. No names or citations. Output two independent numerical expressions.
For each journal A is initially installed and B is the proposed upgrade. Each window W0,W1,W2 contains two different later papers. Both programs make one selection or abstention per document. A point means a correct choice or true abstention. Brier loss is a separate proxy, lower is better. The score is total points on W1 and W2. Both starting orientations are evaluated.
install: after observing W0 a positive score switches A to B for W1. Zero or negative leaves A for both W1 and W2 and no second action. restore: after installation and observing W0,W1, a positive score returns to A for W2. Zero or negative keeps B for W2. Switching has no additional cost.
Every feature is relative to the CURRENT program: A for install, B for restore. Other means the option you could change to. All latest counts are on two papers. Integers only.
o=1
u=latest OTHER correct count minus CURRENT correct count
p=sign of latest CURRENT mean Brier loss minus OTHER loss
d=latest OTHER abstention count minus CURRENT abstention count
e=p for absolute latest mean loss gap at least 0.10, otherwise zero
t=1 for u=0, otherwise zero
b=1 if u and p strictly oppose, otherwise zero
c=cumulative OTHER correct minus CURRENT correct
l=sign of cumulative CURRENT loss minus OTHER loss
v=previous count difference like u (W0 for restore, zero on install)
w=previous loss sign like p (W0 for restore, zero on install)
x=latest CURRENT correct count
Each expression is 1 to 12 terms, separated by single spaces. Each term has exactly six ASCII characters: mandatory plus or minus, two decimal digits, three lowercase feature letters. Multiply the signed number by all three features and sum terms. Use o to pad. Example syntax for 3 times t minus 5 times b times d is +03too -05bdo. No punctuation, newlines, markup or other syntax inside either expression. Return strings install, restore, hypothesis and falsifier. The last two should briefly state the rationale and a counterexample to look for.
"""


def prompt(old=None,stats=None):
    if old is None:
        need(stats is None)
        return TASK+"Design both functions without training observations."
    need(len(old)==2 and all(parse(v)==v for v in old))
    need(type(stats) is str and len(stats.splitlines())==30)
    return TASK+"""Update your last two functions. Retain them if the evidence is too noisy. Corrections should apply to new journals and new method pairs.
Each row gives counts of decisions beneficial, harmful or tied against the other program on the next window, and the signed sum of point differences. Install/reject actions compare W1. Rollback/retain compare W2 only when the installation was reached. Forced_back/forced_keep compare W2 under a common forced W1 installation, including shadow cases, and overlap with reached second actions. Up means u positive, down negative. Tied categories mean u zero and the OTHER has better, same or worse recent Brier. Rows share reports and are not independent replications.
Previous install """+old[0]+"\nPrevious restore "+old[1]+"\nAction Evidence Beneficial Harmful Tied Net\n"+stats+"\nReturn the two complete functions."
