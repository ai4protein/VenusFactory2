"""Writer input is limited to one parent and its assigned development panel."""
from compare import ARMS, Program, train_set, preview
from frame import pack, need

FIELDS = ("program","hypothesis","falsifier")

TASK = """Design two short arithmetic expressions for a retrospective bibliographic coverage decision. No tools. Return three strings. program must itself be compact JSON with exactly offer and restore keys. hypothesis and falsifier must each be brief and testable.

One journal has hit counts X,Y,T,Z in four ordered triplets of papers. Minimize mean per-paper Brier loss of the final estimate on Z. The old estimate r=(X+1)/5, current c=(X+Y+1)/8. Before T your offer expression sees only x=X/3, y=Y/3, r,c. Its output clipped to [0,1], nearest 1/120 with ties upward, gives q. In the primary comparison q is replaced by (Y+1)/5 for all writers. In a second comparison q is your proposal. Support and target always use the same mode. Try to improve both.

On T select b=q only if strictly lower Brier loss than c, else b=c. t=T/3, d=(b-r)*(b+r-2*t). If restore score >0 choose r else b. Then reveal Z and observe g=(b-r)*(b+r-2*Z/3) even if you did not restore. Positive g means restoring would help. No Z in decisions.

Restore may use x,y,r,c,q,t,b,d and n,m,bias,rate,miss,wrong. First replay your program on six support journals in order. Only earlier completed supports matching the sign stratum d>0 versus d<=0 are used. n is their count. m is mean g. bias is mean g-d. rate is mean Z/3. miss is mean of positive g when your own program did not restore, zero otherwise. wrong is mean of -g when it restored and g was negative, zero otherwise. All means divide by n including zeros. All history fields zero with no matches. The frozen support is applied to six targets independently, resetting for each new group. Also seek good performance when no support is provided. Avoid relying on noise.

Expression grammar: a quoted available variable, numeric literal in [-8,8] at most six decimal places, or JSON array. Binary operators add sub mul div min max, unary abs, ternary ["ifpos",test,yes,no] testing strict positivity. Each binary result clips to [-32,32]. Division returns zero for absolute denominator <0.000001. Maximum 48 nodes and depth 8 per expression, counting the root, operators and leaves. Example program text {"offer":"c","restore":"d"}. No other keys or operators. Approval compares your offer with the active program and any available predecessor on a fresh block using both modes. No need to change an effective rule solely for novelty.
"""


def decode(reply):
    return Program.parse(reply["program"]).to_data()


def prompt(parent=None, arm=None, data=None, g=None, i=None):
    if parent is None:
        return TASK+"Create an initial rule from this specification."
    need(arm in ARMS)
    message = "Revise this approved parent: "+pack(parent.to_data()).decode()
    if arm=="unaided":
        return TASK+message+"No numerical examples are supplied."
    samples = train_set(data,g,i,arm)
    return TASK+message+"""Three development groups follow. Each is [six support rows,six target records]. Row=[X,Y,T,Z]. Each target record=[row,recent,own]. Both decisions of the parent are [120*b,return_bit,43200*g]. These reflect the shown counts. Learn a rule for new journals.
"""+preview(parent,samples)
