"""Post hoc deletion of paths either from averaging or from the whole replay."""
from fractions import Fraction as Q
import json
import check
from learning import State


def direct(waves, policy):
    state, value = State(policy), Q()
    for g, wave in enumerate(waves):
        def column(col):
            return tuple(wave[i][col] if i in wave else None for i in range(4))
        signals = tuple(wave[i][:2] if i in wave else None for i in range(4))
        trial = state.begin(signals).trial(column(2))
        state = trial.finish(column(3))
        if g:
            for path, (_,_,b,c) in wave.items():
                value += {"R":Q(), "W":b/2, "A":(b+c)/2}[trial.actions[path]]
    return value


def contrast(waves, omitted):
    def total(policy):
        rows, _ = check.replay(waves,policy)
        return sum(Q(x["value"]) for x in rows if x["g"]>1 and x["path"] != omitted)
    return (total("joint")-total("fixed"))/12


def analyze():
    ledger = json.loads(check.LEDGER.read_bytes())
    out = {}
    for arm in check.ARMS:
        waves,_ = check.history(ledger, arm)
        out[arm] = []
        for path in range(4):
            limited = [{p:v for p,v in wave.items() if p != path} for wave in waves]
            held = contrast(waves,path)
            refit = contrast(limited,path)
            check.require(refit == (direct(limited,"joint")-direct(limited,"fixed"))/12,
                          "Refit mismatch")
            out[arm].append(dict(omitted=path, frozen=str(held), refit=str(refit)))
    return out


if __name__ == "__main__":
    for name, results in analyze().items():
        print(name)
        for row in results:
            print(row["omitted"], *(format(float(Q(row[k])), "+.6f") for k in ("frozen","refit")))
