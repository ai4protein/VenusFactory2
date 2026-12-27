"""Post hoc cross of proposal origin and admission evidence, with submissions held fixed."""
import json
import delayed
from replay import DATA, SOURCE, gate, independent, portable, trajectory

ARMS = ("linked", "rotated")
COMPARISONS = ("whole_latest", "split_latest", "whole_history", "split_history",
               "whole_later", "split_later")


def combine_reference(source, review, line):
    # The original call sequence was already reconstructed and verified.
    # A new view changes only the arm indexing of the frozen proposals.
    gate.need(source in ARMS and review in ARMS)
    return {"g0":line["g0"],
            **{f"g{t}_{review}":line[f"g{t}_{source}"] for t in range(1,4)}}


def reconstruct(obj):
    blocks = [portable.restore(b) for b in obj["panels"][:3]]
    lines = portable.reconstruct(blocks, obj["revisions"])["trajectories"]
    train = [rows for groups,rows in blocks]
    results = {}
    for technique in COMPARISONS:
        build = delayed.delayed if technique.endswith("later") else trajectory
        for source in ARMS:
            for review in ARMS:
                offers = [combine_reference(source, review, line) for line in lines]
                policies = [build(technique,train,writer,review)[0] for writer in offers]
                results[technique,source,review] = policies
    return results, lines


def run():
    raw = (DATA/"study.json").read_bytes()
    gate.need(portable.digest(raw)==SOURCE)
    data = json.loads(raw)
    portable.sources(data["sources"])
    submitted, lines = reconstruct(data)
    rows = portable.restore(data["panels"][3])[1]
    output = {}
    at_second = {}
    for method in COMPARISONS:
        scores = []
        g2 = []
        for source in ARMS:
            for review in ARMS:
                choices = [seq[-1] for seq in submitted[method,source,review]]
                result = independent.simulate(rows,choices)[0]
                scores.append([result["raw"],result["forced"]])
                if method.endswith("later"):
                    g2.append(scores[-1])
                else:
                    earlier = [seq[2] for seq in submitted[method,source,review]]
                    v = independent.simulate(rows,earlier)[0]
                    g2.append([v["raw"],v["forced"]])
        output[method] = scores
        at_second[method] = g2
    end = submitted["split_history","linked","linked"]
    same = [list(path[-1])==source["g3_linked"] for path,source in zip(end,lines,strict=True)]
    repeated = [line["g2_linked"]==line["g3_linked"] for line in lines]
    return dict(scores=output,at_second=at_second,same_endpoint=same,resubmitted=repeated)


if __name__=="__main__":
    results = run()
    print(results)
    print(portable.digest(portable.pack(results)))
