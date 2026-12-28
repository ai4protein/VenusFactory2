"""The only model-facing task. No tools or biomedical content."""
import json
from rounds import Program
from rounds import pack, need

FIELDS = ("sample", "edit", "gate", "hypothesis", "falsifier")

TASK = """Revise a numerical strategy for an anonymous literature screening agent. No tools. Return five strings. Each of sample, edit, gate must contain ONE compact JSON expression as specified below. Also give a brief testable hypothesis and falsifier. No code or Markdown. Optimize future target hits per two reads after learning from limited earlier feedback. Programs transfer to a different collection. Respect strong incumbent rankings. Avoid false adoptions, misses by holding, and bad reversions. Learn from the current program's errors.

Each pool has eight articles, with six rank scores 0 worst to 7 best. A rule chooses the top two by a weighted sum (total weight 120). Columns 1-6: title words, abstract words, title triples, abstract pairs, structure, joint linear fit. Start all weight on column 6. Each round first sample two labels per proposal pool, generate a ranker, then sample two per separate check pool to decide. There are no other labels. Each pair has probability 1/4 uniform plus 3/4 proportional to the product of the two tickets. In one pool use b_i=(binary label minus 0.5)/inclusion_probability for each observed row. Estimated gain over holding is sum of b_i times (alternative top-two flag minus incumbent top-two flag). Unbiased for fixed lists but noisy.

sample gives a ticket for ONE article truncated to integer and clamped to [1,16]. Only variables h,a,r = flags in current, proposed, predecessor top two. Absent alternative uses h. b=1 on check pools, 0 on proposal pools. d=abs(h-a)+abs(h-r), u=fraction of six columns putting this article in their top two, v=(highest rank minus lowest)/7 across columns.

edit gives support for ONE of the six columns, evaluated six times. Only variables j=column number 1..6, q=current weight fraction, p=predecessor fraction or q, x=mean over proposal pools of sum_i b_i*(rank_ij/7-0.5), l=mean estimated gain of this column alone over holding, n=number of proposal pools, e,f,w below. Round each output to six decimals, normalize positive parts, blend 50:50 with incumbent, hold if no positive parts.

gate scores an alternative on check pools. Only variables t=0 adoption or 1 rollback, g=its mean estimated gain, z=other alternative's mean or zero if absent, c=mean absolute per-pool gain estimate, m=total observed rows where this action and holding disagree, n=number of check pools, v=mean count of all differing rows per pool divided by four, e,f,w below. Highest score wins. Ties: hold (score zero), adopt, rollback. Exclude adoption of identical incumbent or predecessor. Adoption saves the incumbent, rollback pops one saved version when available.

For edit and gate, e,f,w are noisy delayed costs estimated from current proposal pools. Prior adoption: e=max(0,old minus current yield estimate). Prior hold: f=max(0,declined minus current). Prior rollback: w=max(0,displaced minus current). Use zero for other fields.

An expression is one JSON variable string, literal number [-8,8] at most 6 decimals, or JSON array with operator then arguments. Binary add sub mul div min max, unary abs, ternary ["ifpos",test,yes,no] uses strict positivity. Binary results clip to [-32,32]. Division returns zero below absolute denominator 0.000001. Limit each expression to 48 total nodes including leaves, depth 8 including root and leaves. Prefer short rules. Example sample expression ["add",1,["mul",8,"d"]], edit expression "x", gate expression "g". Return each as a separate field string.
"""


def decode(reply):
    values = {}
    for name in FIELDS[:3]:
        text = reply[name].strip()
        need(0 < len(text) <= 1600)
        # A bare one-letter variable and a quoted JSON variable are equivalent.
        values[name] = '"'+text+'"' if len(text) == 1 and text in "abcdefghijklmnopqrstuvwxyz" else text
        json.loads(values[name])
    compact = "{" + ",".join('"'+name+'":'+v for name,v in values.items()) + "}"
    return Program.parse(compact).export()


def prompt(parent, rows):
    body = TASK + "Parent program: " + pack(parent.export()).decode()
    if not rows:
        return body + "\nNo numerical examples this round."
    return body + """
Independent stream summaries from the latest round, rounded for display. Each row is [incumbent weights,x vector,l vector,[e,f,w],proposal weights,[[g,c,m,v,allowed] for adoption then rollback],chosen action,total positive labels observed across both phases,total pools]. First two pools are for proposal. Inputs may be noisy or uninformative. Never assume unobserved labels are negative.
""" + pack(rows).decode()
