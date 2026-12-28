"""Post hoc bounds for three-state policies. No winner is used for updates."""
from fractions import Fraction
from itertools import product
import sys

from corpus import HERE, need, pack, value, sha, save
from episodes import first, pairs


def number(v):
    return round(float(v),9)


def inventory(groups):
    table = [[Fraction() for _ in range(3)] for _ in range(3)]
    sizes = [0]*3
    mass = [Fraction() for _ in range(3)]
    oracle = Fraction()
    best = [0]*3
    ambiguities = 0
    for group in groups:
        denominator = len(groups)*len(group)
        for screen,audit in pairs([group]):
            w = first(screen)
            sizes[w] += 1
            mass[w] += Fraction(1,denominator)
            for j,cost in enumerate(audit):
                table[w][j] += Fraction(cost,denominator*1000)
            oracle += Fraction(min(audit),denominator*1000)
            best[first(audit)] += 1
            ambiguities += int(audit.count(min(audit))>1)
    need(sum(mass)==1 and min(mass)>0)
    cells = [dict(winner=i,count=sizes[i],weight=number(mass[i]),
                  mean=[number(cost/mass[i]) for cost in row],
                  adopt=number((row[0]-row[1])/mass[i]),revert=number((row[0]-row[2])/mass[i]))
             for i,row in enumerate(table)]
    outcomes = {m:sum(table[w][j] for w,j in enumerate(m)) for m in product(range(3),repeat=3)}
    constants = {j:outcomes[j,j,j] for j in range(3)}
    choice = min(outcomes,key=outcomes.get)
    universal = min(constants,key=constants.get)
    need(outcomes[choice]==sum(min(row) for row in table))
    need(oracle<=outcomes[choice]<=constants[universal])
    return dict(cells=cells,oracle_actions=best,oracle_ties=ambiguities,
                all_maps={"".join(map(str,m)):number(loss) for m,loss in outcomes.items()},
                constant=universal,winner_map=list(choice),
                best_constant=number(constants[universal]),best_winner=number(outcomes[choice]),
                full_oracle=number(oracle),winner_room=number(constants[universal]-outcomes[choice]),
                extra_room=number(outcomes[choice]-oracle))


def report(root):
    proof = value(root/"replay.lock")
    for key,file in (("test","test.lock"),("programs","programs.lock"),("results","results.json")):
        need(proof[key]==sha((root/file).read_bytes()))
    need(value(root/"test.lock")["held"]==sha((root/"held.json").read_bytes()))
    need(value(root/"programs.lock")["split"]==sha((root/"development.lock").read_bytes()))
    need(value(root/"development.lock")["panel"]==sha((root/"development.json").read_bytes()))
    dev = value(root/"development.json")
    output = dict(development=inventory([g for wave in dev for g in wave]))
    results = value(root/"results.json")
    for task,groups in value(root/"held.json").items():
        table = inventory(groups)
        curves = results["answers"][task]["profiles"]
        for k,label in (("000","hold"),("111","adopt"),("222","revert"),("012","screen")):
            need(table["all_maps"][k]==curves["base."+label]["loss"])
        need(abs(curves["paired.4.warm"]["loss"]-table["full_oracle"]-
                 curves["paired.4.warm"]["regret"])<2e-9)
        output[task] = table
    return output


if __name__=="__main__":
    data = report(HERE)
    path = HERE/"bounds.json"
    if sys.argv[1:]==["--save"]:
        save(path,data)
    else:
        need(len(sys.argv)==1)
    need(path.read_bytes()==pack(data))
    print(sha(pack(data)))
