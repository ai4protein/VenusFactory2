"""Two nested reviews, charged by scheduled reading slots."""
from dataclasses import dataclass
import numpy as np

import learning as l
from features import take, LIMIT
from tally import need, digest, wire
from agent.scientist.evidence_lab.sequential_review import Comparison, Ledger

ACTIONS = ("refuse","withdraw","restore","retain")
PRICE = 100*l.UNIT
LOSSES = ("missed_trial","harmful_trial","missed_installation","harmful_installation",
          "wrong_restore","missed_restore")


def key(*parts):
    return digest(wire(parts))


def divide(value,n):
    need((type(value) is int or isinstance(value,np.signedinteger)) and type(n) is int and n>0,
         "integral units")
    q,r = divmod(int(value),n)
    need(r==0,"nonintegral measurement")
    return int(q)


def episode(book,record,stage):
    a,b,c,d = stage
    book = book.start(record,a)
    for name,value in zip(("trial","monitor","follow_up"),(b,c,d),strict=True):
        book = book.observe(record,name,value)
    r = book.completed[-1]
    need(max(0,b,b+c,b+c+d)==r.realized+sum(r.losses.values()),"regret conservation")
    return book,r


def details(r):
    return dict(prefix=[*r.prefix,r.follow_up],cuts=list(r.review.policy.cuts),
                votes=list(r.review.votes),action=ACTIONS.index(r.review.action),
                costs=[r.losses[k] for k in LOSSES],realized=r.realized)


def display(value,denom=1):
    return round(value/(denom*l.UNIT),5)


@dataclass(frozen=True,slots=True)
class Query:
    x: np.ndarray
    target: np.ndarray
    hit: int
    solo: tuple

    def recommend(self,main,products):
        values = l.scores(self.x,main,products)
        order = take(values)
        tied = int(len(order)==LIMIT and int((values>=values[order[-1]]).sum())>LIMIT)
        return int(self.target[list(order)].sum()),tied


def blocks(panel):
    need(len(panel)>0,"no episodes")
    width = len(panel[0])
    r = divide(len(panel),16)
    need(1<=width<=10 and 1<=r<=5 and all(len(block)==width for block in panel),
         "complete balanced questions")
    return r,width,divide(PRICE,LIMIT*width)


def lower(panel,tree,*,adapt=True,relearn=True,prior=None):
    r,width,tick = blocks(panel)
    mark = l.fingerprint(tree)
    book = Ledger(prior=prior or l.policy(tree),learn=relearn)
    history,record = [],[]
    for start in range(0,len(panel),4):
        main = l.weights(tree,history if adapt else [])
        own,base,ties = [],[],[]
        solo = [0]*l.SIZE
        for group in panel[start:start+4]:
            predictions = [q.recommend(main,tree["pairs"]) for q in group]
            own.append(sum(h for h,_ in predictions))
            ties.append(sum(t for _,t in predictions))
            base.append(sum(q.hit for q in group))
            for q in group:
                for i,v in enumerate(q.solo):
                    solo[i] += int(v-q.hit)*tick
        stage = [(a-b)*tick for a,b in zip(own,base,strict=True)]
        case = Comparison(key("lower",mark,start),key("reference"),mark)
        book,out = episode(book,case,stage)
        history.append((tuple(solo),out))
        record.append(dict(weights=list(main),own=own,base=base,cutoff_ties=ties,solo=solo,**details(out)))
    return record


def gains(a,b):
    need(len(a)==len(b) and len(a)%4==0 and len(a)>0,"comparable offers")
    r = len(a)//4
    delta = [x["realized"]-y["realized"] for x,y in zip(a,b,strict=True)]
    return [divide(sum(delta[j:j+r]),4*r) for j in range(0,len(a),r)]


def review(history, incumbent, proposed, a, b, generation):
    if proposed is None or proposed==incumbent:
        return history,incumbent,None
    parent,candidate = map(l.fingerprint,(incumbent,proposed))
    case = Comparison(key("upper",generation),parent,candidate)
    book,out = episode(history,case,gains(a,b))
    if out.review.action=="retain":
        book = book.revise(l.policy(proposed),learn=True)
        incumbent = proposed
    return book,incumbent,details(out)


def summarize(path,upper):
    n = 4*len(path)
    proposal = dict(
        solo=[display(sum(r["solo"][i] for r in path),n) for i in range(l.SIZE)],
        forced=display(sum(sum(r["prefix"]) for r in path),n),
        realized=display(sum(r["realized"] for r in path),n),
        actions=[sum(r["action"]==j for r in path) for j in range(4)],
        errors=[sum(r["costs"][j]>0 for r in path) for j in range(6)],
        costs=[display(sum(r["costs"][j] for r in path),n) for j in range(6)],
        upper=None)
    if upper is not None:
        proposal["upper"] = dict(gains=[display(v) for v in upper["prefix"]],
                                 action=upper["action"],costs=[display(v,4) for v in upper["costs"]])
    return proposal


def generate_paths(panel,programs):
    return {pid:lower(panel,tree) for pid,tree in programs.items()}


def new_states(arms):
    return {a:[(Ledger(),l.START) for _ in range(6)] for a in arms}


def step(states,submitted,g,*,panel=None,paths=None):
    need((panel is None)!=(paths is None) and set(states)==set(submitted),"stage")
    methods = {}
    for arm,lines in states.items():
        need(len(lines)==len(submitted[arm])==6,"line coverage")
        for (_,parent),proposed in zip(lines,submitted[arm],strict=True):
            for p in (parent,l.START if proposed is None else proposed):
                methods[l.fingerprint(p)] = p
    if panel==[] or paths=={}:
        rows = {a:[dict(program=p,parent=l.fingerprint(parent),installed=l.fingerprint(parent),
                        status="incomplete",upper=None,report=None)
                   for (_,parent),p in zip(lines,submitted[a],strict=True)] for a,lines in states.items()}
        return states,rows,{}
    if paths is None:
        paths = generate_paths(panel,methods)
    need(set(paths)==set(methods),"offers")
    next_states,rows = {},{}
    for arm,lines in states.items():
        next_states[arm],rows[arm] = [],[]
        for i,(history,parent) in enumerate(lines):
            p = submitted[arm][i]
            forced = p if p is not None else l.START
            a,b = paths[l.fingerprint(forced)],paths[l.fingerprint(parent)]
            book,next_p,upper = review(history,parent,p,a,b,g)
            next_states[arm].append((book,next_p))
            status = "missing" if p is None else "duplicate" if p==parent else "offered"
            rows[arm].append(dict(program=p,parent=l.fingerprint(parent),installed=l.fingerprint(next_p),
                                  status=status,upper=upper,report=None if p is None else summarize(a,upper)))
    return next_states,rows,paths
