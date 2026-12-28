"""Inputs for local authors contain only rule syntax and anonymous errors."""
import random
from episodes import Gate
from corpus import pack, need

ARMS = ("paired","permuted","unaided")
FIELDS = ("program","hypothesis","falsifier")

TASK = """Write a rule for which literature screening classifier to use. No tools. Respond with three strings. program is itself compact JSON with exactly adopt and revert expression keys. Give a brief testable hypothesis and a falsifier in the other fields.

On each independent decision three versions are available: 0 hold (trained on old and new collections), 1 adopt (new alone), 2 revert (old alone). They score the same four abstracts against curation relevance judgments. Choose one before observing follow-up on eight different abstracts. Minimize mean follow-up Brier loss on unseen queues. Scores are 0, adopt expression, revert expression. Highest wins, first on ties. Try to exploit the pairing of past screens and follow-ups, including harmful switches and missed opportunities. Aim to improve actual loss as well as the value of past feedback relative to empty memory. A version consistently good on one source may not transfer.

Variables in expressions: h,a,r = current screen losses in [0,1] for actions 0,1,2. x=h-a, y=h-r. w=lowest screen loss action index (ties first). n=count of past screens with this same winner w. For each suffix a or r consider that alternative versus holding. ga,gr are mean follow-up gains over holding across all closed decisions. ua,ur are mean residuals (follow-up gain minus screen gain) across all closed decisions. ma,mr and ba,br are the respective means restricted to n matches. ea,er are mean costs of taking that switch on screen when its follow-up was worse than holding. fa,fr are mean missed gains when the screen winner was different and that switch would have beaten it at follow-up. Each e,f includes zeros for all other cases and divides by n. Use zero for empty means. Available memory may be empty, short or long. No follow-up from the new queue is available.

Each expression is a quoted variable, a numeric literal in [-8,8] of at most six decimal places, or a JSON array [operator,arguments...]. Binary add sub mul div min max, unary abs, ternary ["ifpos",test,yes,no] uses strict positivity. Binary results clip to [-32,32]. Division returns zero for absolute denominator below 0.000001. At most 48 nodes and depth 8 per expression, counting operators and leaves. No extra keys, no custom syntax. A valid example program string contains {"adopt":"x","revert":"y"}.
"""


def decode(reply):
    return Gate.parse(reply["program"]).to_data()


def shuffle(rows,seed):
    indices = list(range(len(rows)))
    random.Random(seed).shuffle(indices)
    return [[row[0],rows[i][1]] for row,i in zip(rows,indices,strict=True)]


def shown(rows,arm,wave,line):
    need(arm in ARMS)
    if arm=="unaided":
        return []
    if arm=="paired":
        return rows
    return shuffle(rows,480300+10*wave+line)


def prompt(parent=None,history=None,examples=None):
    if parent is None:
        return TASK+"Write the initial policy without examples."
    start = TASK+"Revise this parent: "+pack(parent.to_data()).decode()
    if not examples:
        return start+"\nNo numerical examples provided."
    rows = [[s,t,parent.choose(s,history)] for s,t in examples]
    return start+"""
Each row is [screen losses,follow-up losses,parent action with previous memory]. Only here the losses are integers. Divide them by 1000000. The follow-up triples let you review even decisions the parent declined. Learn for future unseen screens.
"""+pack(rows).decode()
