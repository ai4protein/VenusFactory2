"""Linear contrasts. Higher favors the proposed improvement unless noted in HYPOTHESES."""
from dataclasses import dataclass

from editions import need
from monthly import item
from terminal_cost import FIXED, EVENTS


@dataclass(frozen=True)
class Term:
    field: str
    generation: int = 5
    arm: str = "paired"

    def source(self, block):
        if self.arm == "fixed":
            return "fixed"
        return item(block,self.arm,self.generation)

    def unit(self):
        return 1_000_000 if self.field in {"J_"+k for k in EVENTS} else 1


def fixed(field):
    return Term(field,0,"fixed")


@dataclass(frozen=True)
class Contrast:
    name: str
    family: str
    test: str
    weights: tuple
    divisor: int = 1

    def __post_init__(self):
        need(type(self.divisor) is int and self.divisor in (1,2,10))
        need(self.test in ("margin","positive","preserve","difference","describe"))
        need(all(type(c) is int and c and type(t) is Term for c,t in self.weights))
        need(len({t for _,t in self.weights}) == len(self.weights) and self.weights)

    def numerator(self, table, block):
        return sum(c*t.unit()*table[t.source(block)][t.field] for c,t in self.weights)


def targets():
    rows = []
    def diff(name, high, low, family="description", test="describe"):
        # For losses put the comparison first so that positive favors the proposed method.
        rows.append(Contrast(name,family,test,((1,high),(-1,low))))

    for metric in ("A","D","J"):
        family = "decisions" if metric == "J" else "learning"
        preferred = Term(metric)
        def gain(name, new, old, test):
            high,low = (new,old) if metric == "A" else (old,new)
            diff(metric+"."+name,high,low,family,test)
        gain("G5-G1",preferred,Term(metric,1),"margin")
        for arm in ("displaced","withheld"):
            gain("vs-"+arm,preferred,Term(metric,5,arm),"margin")
        direction = 1 if metric == "A" else -1
        trend = tuple(((j-3)*direction,Term(metric,j)) for j in (1,2,4,5))
        rows.append(Contrast(metric+".slope",family,"positive",trend,10))
        gain("G5-G3",preferred,Term(metric,3),"positive")
        for g in range(2,6):
            gain(f"G{g}-G{g-1}",Term(metric,g),Term(metric,g-1),"preserve")
    rows.append(Contrast("A.G5","learning","positive",((1,Term("A")),)))
    diff("C.G5-G1",Term("C",1),Term("C"),"learning","preserve")
    diff("J.vs-prefix",fixed("prefix"),Term("J"),"decisions","margin")

    checks = {"G5-G1":Term("E",1),"G5-G3":Term("E",3),
              "vs-displaced":Term("E",5,"displaced"),"vs-withheld":Term("E",5,"withheld"),
              "vs-F":Term("F"),"vs-P":Term("P"),"vs-D":Term("D")}
    for method in FIXED:
        checks["vs-"+method] = fixed(method)
        diff("D.vs-"+method,fixed(method),Term("D"))
    for label,reference in checks.items():
        diff("E."+label,reference,Term("E"),"procedure","margin")

    for k in ("M","N","U","H"):
        diff(k+".G5-G1",Term(k,1),Term(k))
        own = "J" if k in ("H","M") else "E"
        if own == "J":
            diff("J.vs-"+k,Term(k),Term(own),"credit","margin")
        else:
            diff("E.vs-"+k,Term(k),Term(own))
    for control in ("keep","install","back"):
        diff("J.vs-"+control,fixed(control),Term("J"))
    for i in (4,5):
        for k in ("J","A","D","E"):
            name = f"order.{k}.G{i}"
            if k == "A":
                diff(name,Term(k,i),Term(k,i,"swapped"))
            elif k == "J":
                diff(name,Term(k,i,"swapped"),Term(k,i),"order","difference")
            else:
                diff(name,Term(k,i,"swapped"),Term(k,i))
    diff("C.G5-G3",Term("C",3),Term("C"))
    for k in ("C","E"):
        for g in (3,4,5):
            diff(f"{k}.G{g}-G{g-1}",Term(k,g-1),Term(k,g))
    for k in ("C","D","A","J","E"):
        for g in (4,5):
            alt = Term(k,g,"swapped")
            if k == "A":
                diff(f"swapped.{k}.G{g}-G3",alt,Term(k,3))
            else:
                diff(f"swapped.{k}.G{g}-G3",Term(k,3),alt)

    # 35 applies G3 choice scores to G5 credit. 53 does the reverse.
    for name,x,y in (("choice","J35","J53"),("credit","J53","J35")):
        rows.append(Contrast("J.G5-G3."+name,"mechanism","describe",
                             ((1,Term("J",3)),(1,Term(x)),(-1,Term(y)),(-1,Term("J"))),2))
    for event in EVENTS:
        rate = "J_"+event
        gap = "J_cost_"+event
        diff(event+".rate",Term(rate,1),Term(rate))
        diff(event+".cost",Term(gap,1),Term(gap))
    need(len({r.name for r in rows}) == len(rows))
    need([sum(r.family == k for r in rows) for k in ("learning","decisions","procedure","credit","order")]
         == [20,10,16,2,2])
    return tuple(rows)


def sensitive(row):
    """The primary terminal, late and order contrasts get additional resampling checks."""
    return (row.name in {k+"."+span for k in ("C","D","A","J","E")
                         for span in ("G5-G1","G5-G3")} or row.name.startswith("order."))
