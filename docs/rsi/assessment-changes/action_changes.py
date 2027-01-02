"""How did paired advice change for exactly the same alternatives?"""
from collections import Counter

from editions import need
from monthly import item,WRITERS,CONDITIONS
from terminal_cost import terminal,loss,ACTIONS


def contrasts():
    for arm in CONDITIONS:
        for i,j in ((2,3),(3,4),(4,5),(3,5),(1,5)):
            if arm == "swapped" and j <= 3:
                continue
            yield f"{arm}.G{j}-G{i}",(arm,i,"J"),(arm,j,"J")
    for g in (4,5):
        yield f"order.G{g}",("swapped",g,"J"),("paired",g,"J")
    for k in ("M","H"):
        yield f"J.vs-{k}",("paired",5,k),("paired",5,"J")
    for k in ("N","U","F","P"):
        yield f"E.vs-{k}",("paired",5,k),("paired",5,"E")


def difference(a,b,y,common):
    old,first = terminal(a)
    new,second = terminal(b)
    if common:
        need(first == second)
    old_p,new_p = first[old],second[new]
    diff = loss(old_p,y)-loss(new_p,y)
    return old,new,int(old_p != new_p),diff


class Switches:
    def __init__(self):
        self.rules = list(contrasts())
        self.matrices = {key:[[Counter(n=0,moved=0,helped=0,hurt=0,gain=0) for _ in range(3)]
                              for _ in range(3)] for key,_,_ in self.rules}
        self.installed = {}
        self.seen = 0

    def accumulate(self,grid,label):
        self.seen += 1
        for b in range(WRITERS):
            def last(arm,g,decision):
                return grid[item(b,arm,g)]["traces"][decision][-1]
            for name,earlier,later in self.rules:
                shared = later[2] == "J"
                i,j,moved,diff = difference(last(*earlier),last(*later),label,shared)
                counts = self.matrices[name][i][j]
                counts.update(n=1,moved=moved,helped=int(diff>0),hurt=int(diff<0),gain=diff)
            for arm in CONDITIONS:
                for g in range(1,6):
                    choices,actor,_,pick,_ = last(arm,g,"E")
                    def version(k):
                        if k == 0:
                            return 1
                        # Offers are right-aligned. Slot four is always generation g.
                        index = k+g-4
                        need(2 <= index <= g)
                        return index
                    old,new = version(actor),version(choices[pick])
                    need(actor == choices[0])
                    name = f"{arm}.G{g}"
                    matrix = self.installed.setdefault(name,[[0]*g for _ in range(g)])
                    matrix[old-1][new-1] += 1

    def audit(self,total):
        n = WRITERS*self.seen
        need(WRITERS*total["fixed"]["n"] == n)
        for name,earlier,later in self.rules:
            matrix = self.matrices[name]
            need(sum(x["n"] for row in matrix for x in row) == n)
            def counts(entry,metric=None):
                arm,g,field = entry
                k = field if metric is None else field+"_"+metric
                return sum(total[item(j,arm,g)][k] for j in range(WRITERS))
            need(sum(x["gain"] for row in matrix for x in row) == counts(earlier)-counts(later))
            for t,method in enumerate(ACTIONS):
                if earlier[2] in ("J","E"):
                    need(sum(v["n"] for v in matrix[t]) == counts(earlier,method))
                need(sum(v[t]["n"] for v in matrix) == counts(later,method))
                for j,cell in enumerate(matrix[t]):
                    need(0 <= cell["helped"]+cell["hurt"] <= cell["moved"] <= cell["n"])
                    if t == j and later[2] == "J":
                        need(cell["gain"] == cell["moved"] == 0)
        for arm in CONDITIONS:
            for g in range(1,6):
                table = self.installed[f"{arm}.G{g}"]
                need(sum(map(sum,table)) == n and len(table) == g)
                actions = Counter({k:0 for k in ACTIONS})
                for i,row in enumerate(table):
                    for j,c in enumerate(row):
                        actions["keep" if i==j else "install" if i<j else "return"] += c
                for k in ACTIONS:
                    need(actions[k] == sum(total[item(b,arm,g)]["E_"+k] for b in range(WRITERS)))
        return dict(blocks=WRITERS,manuscripts=self.seen,pairs=n,actions=list(ACTIONS),
                    changes=self.matrices,versions=self.installed)
