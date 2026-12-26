"""Post hoc orientation stress test. All learned coefficients remain frozen."""
from collections import Counter
import json
import independent as exact


def compare(bank,fit):
    rows={}
    for rule,g in [("gate",None),("retain",None),("H",None),("pooled",None),
                   ("learned",4),("historical",4),("rotated",4)]:
        table=Counter()
        for p in exact.PATHS:
            beta=fit(p,g,rule) if g else None
            for arm in exact.ARMS:
                for h,a,b,c,_ in bank[p,arm,5]:
                    def score(sign):
                        act,_=exact.decide(rule,beta,sign*h,sign*a,sign*b,None)
                        gain=sign*{"R":0,"W":b,"A":b+c}[act]
                        return act,max(0,sign*b,sign*(b+c))-gain
                    normal,loss=score(1)
                    inverse,flip=score(-1)
                    table["natural_loss"]+=loss
                    table["reversed_loss"]+=flip
                    table["pairs"]+=1
                    table["material"]+=int(b!=0 or c!=0)
                    if b or c:
                        table["both_accept"]+=normal==inverse=="A"
                        table["same_action"]+=normal==inverse
                        table["opposite_end"]+=(normal=="A")!=(inverse=="A")
        den=exact.PER_OFFER*table["pairs"]
        rows[rule]=dict(table,natural=table["natural_loss"]/den,
                        reversed=table["reversed_loss"]/den,
                        balanced=(table["natural_loss"]+table["reversed_loss"])/(2*den))
    return rows


def main():
    logs=json.loads((exact.ROOT/"decisions.json").read_bytes())["histories"]
    cohorts={year:exact.series(year,logs)[0] for year in ("2020","2021")}
    return {y:compare(cohorts[y],exact.fitted(cohorts[z])) for y,z in
            [("2021","2020"),("2020","2021")]}


if __name__=="__main__":
    print(json.dumps(main(),sort_keys=True,indent=2))
