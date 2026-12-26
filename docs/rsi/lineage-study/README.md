# Learning to revise a literature screening strategy

A researcher choosing among methods makes two decisions. First, is a new proposal worth a trial? After seeing the trial result, should it remain in use? An early loss is still a loss if the program is later withdrawn. The experiment records both decisions and asks whether experience improves the next proposal and the rule that judges it.

[Findings](results.md) · [Study protocol](PROTOCOL.md) · [Numerical methods](ASSESSMENT.md) · [Acquisition](acquisition/README.md) · [Withdrawal analysis](MATCHING.md) · [Evidence review](REVIEW.md) · [Validation](validation.md)

## What can change

A local Codex client receives prior numerical programs, outcomes and a record of how decisions went wrong. It proposes a new combination of ranking features, a distribution over methods, two decision rules and a gate for evaluating later upgrades. The proposal is parsed as bounded integers. No model-supplied code runs. The current gate decides which components to retain. The result changes the evidence in the next prompt. The experiment leaves the production system unchanged.

| Condition | Feedback about earlier offers | Which gate acts on upgrades |
|---|---|---|
| Adaptive | Correct action labels | Inherited gate |
| Blind | Action tables omitted | Inherited gate |
| Mixed | Labels rotated within each historical round | Inherited gate |
| Fixed | Correct action labels | Fixed gate throughout |

The four conditions share their first proposal on each of 12 paths. A repeated prompt uses the same physical response throughout a generation. The number of calls can therefore be smaller than the 240 logical proposal slots. Later proposals are evaluated even if they were rejected. Each failure remains in its slot.

The endpoint is recovery of cited papers from title-based rankings. It is observed for every ranking method once a pool has been revealed. This design lets us assess a refused option, a trial that ended early and one that continued on identical evidence. Outcomes reflect how review bibliographies were assembled. There are many reasons why a relevant paper may be absent from a bibliography.

## Reproduce from the public records

Use a clean checkout at the version of this study and a recent CPython with its standard library. From the repository root, run the following commands in order. All default commands use local files. They do not request model responses, query bibliographic services, install packages, or alter the evidence.

~~~sh
python -E -B -S -X utf8 -m scripts.evidence_lab.lineage_corpus_publish
python -E -B -S -X utf8 -m scripts.evidence_lab.evaluate_lineage
python -E -B -S -X utf8 -m scripts.evidence_lab.lineage_tables
python -E -B -S -X utf8 -m scripts.evidence_lab.lineage_matching
python -E -B -S -X utf8 -m scripts.evidence_lab.lineage_reachability
python -E -B -S -X utf8 -m scripts.evidence_lab.evaluate_lineage_repair
~~~

The [numerical panel](panel.json) is the starting point for public assessment replay. Query text, candidates, identifiers and earlier exclusion lists remain in the local source archive. The public record allows recomputation from ranker credits and inspection of the [source checks](source_check.json). A separate source audit uses the original local data. Repeating a query to a changing service cannot recreate that snapshot.

The final two commands reproduce the [range of attainable decisions](reachability/README.md) and the [one-step correction](repair/README.md) on development histories. These analyses were motivated by the observations through G3. They do not contribute to the primary tests.

## Evidence trail

| Record | What to check |
|---|---|
| [Allocation](slots.json) and [methods](methods.json) | Seed, development panels, prior, prompt and policy code, evaluation sources and two independent inventories |
| [Receipts](calls/) and [call manifest](locked.json) | Prompt bytes, requested settings, outputs, errors and usage for each physical request |
| [Development](decisions.json) and [audit](development.json) | Parents, offered rules, all three batches, two component decisions, actual successors and differences from a fixed gate on the same offer |
| [Development lock](frozen.json) | Binding of methods, calls and pre-assessment checks |
| [2021 credit](2021_rank.json) and [2020 credit](2020_rank.json) | Group scores for offers, survivors, memory interventions, fixed methods and common G1 contexts |
| [2021 supervision](2021_supervisor.json) and [2020 supervision](2020_supervisor.json) | Costs, G5 actions, terminal errors, availability of corrective decisions and paired action changes |
| [Full estimates](summary.json) and [evaluation manifest](evaluation.json) | Paired differences, uncertainty, deletion diagnostics, order checks, all criteria and audit counts |
| [Secondary methods](matching_methods.json) and [attribution](targeting.json) | Separately specified withdrawal comparison with [2021](matching/2021.csv) and [2020](matching/2020.csv) strata |

## Using the tables

All credits, regret estimates and contrasts below are in percentage points unless noted. The sign of a change always favors the later or adaptive rule when positive. Absolute regret is better when smaller. R denotes refusal, A continued use and W withdrawal after trial.

- [Contrasts](tables/contrasts.csv) contains all 84 primary estimates. The last three numbers count bootstrap signs. Marginal standard errors and deletion ranges describe variation along one axis at a time.
- [Trajectories](tables/trajectories.csv) gives one row per year, condition, path and generation. Blank intervention fields indicate a comparison specified for adaptive only. The common column evaluates generated distributions in the G1 states. [References](tables/references.csv) includes all 16 fixed columns in zero-based order and the specified online rules.
- [Within-group decisions](tables/inner_actions.csv) counts changes relative to the preceding incumbent and to the historical leader. The gain, regret and leader delta sums use hundredths of a basis point across two scored periods per event. For a mean per-period contribution, divide a branch sum by 20,000 times the desired event count. Retain all events in the denominator to decompose a total.
- [Supervisors](tables/supervisors.csv) and [path means](tables/supervisor_paths.csv) use the same offer bank within each judging path. Helped, harmed and tied refer only to the last period of a withdrawal. [Paired transitions](tables/transitions.csv) compares G5 with G1 and the original fixed supervisor. The terminal correction column is a signed net reduction in terminal errors.
- [Switches](tables/switches.csv) counts judges that changed at least one fixed action. [Support](tables/support.csv) counts originating offers and sets of groups with a detrimental, neutral or beneficial alternative. [Order](tables/order.csv) holds set membership fixed and changes the order of the three periods. Only order 123 enters the primary assessment.
- [Calls](tables/calls.csv) gives physical usage with the number of logical uses. Missing usage is blank. [Decisions](tables/decisions.csv) joins each logical assignment to a physical call and identifies the acting and inherited gate. The new search and new gate flags compare an offer with its parent before selection. [Development comparisons](tables/development.csv) changes only the judging rule on the same observed offer. Steps occupy two rows each, one per component.
