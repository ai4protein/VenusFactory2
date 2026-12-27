"""Distinguish a permutation of outcomes, a changed report, and a changed prompt."""
import json

import loop
from reader import digest, require, save, wire


def inspect(report):
    require(not report["stopped"],"partial reports are not full interventions")
    inputs, paths, slots = loop.data(), report["paths"],report["slots"]
    records = []
    for g in range(1,5):
        episode = inputs[g]
        wrong,info = loop.reassign(episode)
        seqs = []
        for p in loop.SEQS:
            path = paths[f"{p}-reassigned"]
            decision = path["path"][g-1]
            tree = slots[decision["slot"]]["program"] or decision["incumbent"]
            actual = loop.play(tree,episode)
            different = loop.play(tree,wrong)
            true_message = loop.report(actual)
            altered = loop.report(different)
            require(decision["mapping"]==dict(**info,different_report=altered!=true_message)
                    and path["reports"][g]==altered,"wrong message")
            linked = slots[loop.slot(g+1,p,"linked")]
            reassigned = slots[loop.slot(g+1,p,"reassigned")]
            path2 = paths[f"{p}-linked"]["path"][g-1]
            linked_tree = slots[path2["slot"]]["program"]
            altered_tree = slots[decision["slot"]]["program"]
            seqs.append(dict(arm_parent_equal=path2["installed"]==decision["installed"],
                     previous_equal=linked_tree==altered_tree,
                     same_action=path2["action"]==decision["action"],
                     same_prompt=linked["prompt_sha256"]==reassigned["prompt_sha256"],
                     same_successor=(None if linked["error"] or reassigned["error"]
                                     else linked["program"]==reassigned["program"]),
                     signal=altered!=true_message,
                     shifted_rows=sum(a!=b for a,b in zip(true_message,altered,strict=True)),
                     changed_choices=sum(a.action!=b.action for a,b in zip(actual,different,strict=True))))
        records.append(dict(source=g,next_revision=g+1,**info,sequences=seqs))
    return records


if __name__=="__main__":
    report = json.loads((loop.BASE/"pilot.json").read_bytes())
    output = dict(source=digest(wire(report)),contrasts=inspect(report))
    save(loop.BASE/"writer_check.json",output)
    for row in output["contrasts"]:
        print(row["source"],row["crossing"],[(c["signal"],c["same_prompt"]) for c in row["sequences"]])
