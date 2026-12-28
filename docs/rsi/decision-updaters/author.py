"""Only validated, bounded decisions are admitted. Never execute author text."""
from dataclasses import dataclass

from panels import ACTIONS, START, Updater, need, pack

FIELDS = ("credit","score","move","prediction")
PREDICTIONS = ("loss","refusal","adoption","reversal","regret")


@dataclass(frozen=True,slots=True)
class Stack:
    current: Updater = START
    history: tuple = ()

    @property
    def previous(self):
        return self.history[-1] if self.history else None

    def options(self,rule):
        return dict(incumbent=self.current,offer=Updater(rule["program"]),older=self.previous)

    def revise(self,rule):
        need(rule["move"] in ACTIONS and rule["prediction"] in PREDICTIONS)
        proposal = Updater(rule["program"])
        if rule["move"]=="install":
            need(proposal!=self.current)
            return Stack(proposal,self.history+(self.current,))
        if rule["move"]=="restore":
            need(self.previous is not None)
            return Stack(self.previous,self.history[:-1])
        return self


def decode(stack,fields):
    item = dict(program=Updater.decode(fields).export(),move=fields["move"].strip(),
                prediction=fields["prediction"].strip())
    stack.revise(item)
    return item


TASK = """Revise your procedure for learning from delayed approval mistakes in anonymous literature indexing. No tools. You author an updater U, not a single forecast. Given a fresh support audit and a parent approval rule, U fits a policy on support and decides on different journals. Aim to lower target Brier loss and increase true benefit of using correctly linked support vs equally large reassigned or empty support. Also outperform fixed methods and direct ridge. No target labels are available during action. Prefer small, transferable revisions.

One task predicts a binary indexing flag for each article. Two flags (0,1) are assessed separately. Journals have four pools of four. W is a global title probability. J is the first pool's positive fraction shrunk by two global prevalence observations. H adds the sum of first-pool errors (truth minus W) divided by six to W, clipped to [0,1]. Start in W (0) or J (1); replace it by the other only if strictly better on pool two. Pool three supplies a check. At pool four keep current (score zero), install H, or restore the displaced method if present. Highest positive score wins, install wins a positive tie. Both starts share the data. A harmful keep misses a better option. Harmful switches underperform keeping. Regret measures gap to best, including switches beating keep.

Return four strings. credit and score are each one compact arithmetic expression. The first sets a regression target for EACH switch option on each completed support audit. Ridge fits that target from [1,4b,4c,8d,2h,w,j,r] with each journal weighted one split across options, penalties 0.5 for intercept, 2 otherwise. Fit separately for each flag, start, parent. The second expression sets each new switch score including the resulting forecast. Both expressions have:
b,c = mean Brier reduction of that option vs keeping on pool two and pool three respectively. Positive favors switch. d and h = mean squared and mean signed probability difference of option minus current on pool four. w=1 if current W; j=1 if a displaced version exists; r=1 for the restore option. p=parent option score, evaluated with three parent rules (b+c)/2, c, (b+3c-d)/4.
Only credit also sees g = realized terminal Brier gain of option vs keep, a = 1 if parent chose that option, and nonnegative f,i,u,v for parent cost of missed gain when keeping, harm of install, harm of restore (each zero unless action taken), and regret.
Only score also sees t = ridge-predicted credit and m = mean support credit for this option type (install vs restore), zero if missing. No fresh support gives t=m=0. Input quantities and final values round to six decimals; final values clip [-1,1].

Expression syntax: a JSON number [-8,8] with <=6 decimal places, a quoted variable, or JSON arrays starting with quoted operator then arguments. add sub mul div min max binary, abs unary, ["ifpos",test,yes,no] uses test>0. Binary calculations clip [-32,32]; division gives zero below absolute denominator 0.000001. Maximum 48 nodes and depth 8 including leaves per expression. No other operators or code. Example credit ["sub","g","p"] score ["add","p",["mul",0.5,"t"]].

move is keep, install (proposal must differ from active U) or restore (only when an older U exists) for your WHOLE updater. Always submit a proposal even if withholding it. prediction names one expected improvement of this proposal vs active U on subsequent journals: loss, refusal, adoption, reversal, or regret (all lower better). Favor overall performance over isolated cost reductions.

Audit fields may be absent or reassigned. models and cohorts give [Brier, refusal, adoption, reversal, regret, keep count, install count, restore count]. First five are means times 10000. parent unchanged; cold active with empty support; ridge credit g and score t. incumbent, offer, older refer to your PRECEDING whole-updater decision, tested on new data including declined alternatives. cohorts split active by flag then start. signals key is four digits r,w,positive c,positive b; entries [option count,chosen count,positive gain count,mean gain vs keep,mean gain vs chosen,mean parent score]. Last three times 10000. Positive gain vs chosen is a missed benefit. Counts pool correlated starts, flags and parents. The displayed audit covers older journals only.
"""


def prompt(stack,audit,last):
    return TASK+pack(dict(active=stack.current.export(),
                          older=stack.previous.export() if stack.previous else None,
                          last=last,audit=audit)).decode()
