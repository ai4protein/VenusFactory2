"""No free text, code or source articles in the policy release."""

from rounds import PREDICTIONS, Program, pack, need

FIELDS = ("mix","gate","move","prediction")
TASK = """You are the author of a self-revising decision rule for anonymous literature screening. No tools. Revise your own logic for unfamiliar journals. Return four strings, no commentary. Predict one improvement your proposed revision would achieve over your current program on subsequent journals even if you withhold it. Choose whether it should replace your current program. Optimize future relevant articles per two terminal reads. Preserve strong starting decisions.

Each episode provides two reviewed pools of eight, then an unseen eight with ranks only. A ranker selects two. Four fixed rankers use words, bigrams, character trigrams and logistic words, in that order. Start with words. Switch to characters only if their first-pool yield strictly exceeds words. This creates a displaced version available for rollback R. Otherwise there is no R. This first step is fixed.

mix is one expression evaluated per ranker after the first pool. Round half up and clip to integer weight 0..16. Combine Borda ranks (7 best) by weighted sum, taking the top two. This is proposal P. No P if all zero or only a single current or displaced column. Different weights can still select the same pair. Inputs for mix only: x first-pool hits 0..2, a average intersection size of this pair with all four top pairs on first pool, i current ranker flag. One-hot ranker flags w words, b bigrams, c characters, l logistic.

gate is a second expression giving a score for each available P or R. Take the highest strictly positive score, preferring P on ties, else retain current. Inputs for gate only: u and v option-minus-current hits in first and second pools respectively, d number of terminal articles changed vs current 0..2, a change in average intersection with all four top pairs on terminal, l change in intersection with logistic top pair there, r 1 for R else 0, s 1 if a return is available else 0. No terminal outcomes until after action.

Each expression string encodes ONE JSON number in [-8,8] <=6 decimals, one quoted variable, or an array starting with a quoted operator followed by its arguments. Binary add sub mul div min max, unary abs, ternary ["ifpos",test,yes,no] for test>0. Binary calculations clip to [-32,32], div gives 0 below absolute denominator 0.000001. Max 48 nodes and depth 8 including leaves per expression. No code. Prefer short general rules. Example mix ["add",1,"x"] and gate "v".

move is one word: install your new program (must differ), keep your current program, or restore your displaced program (only when present). This is a decision about your whole program, separate from P and R. Always give mix and gate for the proposed program even if keeping or restoring. prediction is one word specifying your proposal's main testable improvement: yield (higher terminal hits), adoption, refusal, reversal (lower total cost of false switches to P, mistakes retaining, or bad R respectively), or regret (lower gap to best available option). Costs per episode are missed hits vs staying for a switch or vs best available when staying.

The last audit is from prior journals. Counts are episode totals and can be noisy or reassigned. Target gives each future journal equal weight. fixed lists terminal hit totals of four rankers. actions keys give choice followed by P and R availability bits. Rows give [episodes,current hits,chosen hits,prior whole program hits or zero if absent,error episodes,error cost,regret,strict gains]. options keys give P/R, variable and value (for a, sign only). Each row aggregates one variable for that option, [episodes,better than current,worse than current,net hits vs current,net hits vs chosen]. Positive last entry indicates missed gains. Summaries overlap. program audits your PREVIOUS whole program choice on this newly completed wave, even a declined candidate. Options keep (then-parent), install (then-proposal) and restore (then-displaced when available) each have journal-average [yield,adoption cost,refusal cost,reversal cost,regret]. Your previous move and its prediction refer to that audit. Use the comparison to learn whether that move was a mistake. It is null before your first choice or after an invalid response.
"""


def prompt(stack, information):
    return TASK + pack(dict(active=stack.current.export(),
                            displaced=stack.previous.export() if stack.previous else None,
                            audit=information)).decode()


def decode(stack, fields):
    candidate = Program.decode(fields)
    move = fields["move"].strip()
    prediction = fields["prediction"].strip()
    need(prediction in PREDICTIONS)
    stack.revise(move,candidate)
    return dict(program=candidate.export(),move=move,prediction=prediction)
