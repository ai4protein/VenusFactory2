# Admission improved while rollback decisions lost the gain

Three decision writers reviewed proposed changes to an abstract navigation tool. Each could revise one function for installing a proposal and one for restoring the original method after installation. On a later set of journals and on new proposals, accuracy moved from 84.97% to 84.92% with correctly paired feedback. With feedback reassigned across journals it fell to 84.37%. **The study did not establish that feedback improved the decision rules or that later updates became more effective.**

## What the agent learned from

The [study plan](PLAN.md) fixed the task, split, limits and comparisons before article retrieval. This was a retrospective, noninterventional study. It measures whether an agent can improve how it chooses between two document navigation programs. It cannot assess experimental findings, biological validity or research quality.

The task is to select an occurrence of a target noun in the Results section of a structured abstract, or abstain if none is there. Six author sessions each supplied a pair of numerical locators operating on relative word positions. The six development locators and six evaluation locators had no identical parameter vectors across the split. They share a model family and three design prompts. [Locator instructions and scoring](authored.py) specify the triangular score, earliest maximum and abstention criterion.

A decision writer sees two prior reports from a journal (W0), with both methods' correct counts, abstention counts and loss comparisons. It can retain the original method through W1 and W2, or install the candidate for W1. Only an installation permits the writer to restore the original method for W2. All three windows contain two reports each. Both starting orientations are replayed. One point rewards a correct selection or a correct abstention. The [decision functions](gate.py) combine a bounded set of observed features. Only the two previously authored functions persist between revisions.

Each lineage started from one shared initial policy (G0). Both subsequent arms received three revision calls, one per development batch. Feedback included the direction and magnitude of errors from accepting, rejecting, restoring and retaining. For the control we moved both methods' future outcomes together by half a batch of journals, leaving prior observations intact. Each arm followed the decisions of its own parent. A shift weakens the link to individual history but can preserve overall preferences. G0 received the same within-journal observations during evaluation without further revisions.

## Sample

The 2026 PubMed query returned 18,721 records across January through November and 8,656 remained after record-level filters. The query covers enzyme, peptide and antibody nouns and excludes protein and proteins in the title or abstract. The [separate transfer study](../transfer/README.md) concerns a different query and a previous writer. We do not pool the two studies. The original query and identity filters are described in the plan. Retrieval totals and exclusion counts come from the local sampling record. The anonymous archive can verify the included counts and assigned component sizes only.

| Creation period | Journal appearances | Sampled reports | Author components | Largest component |
|---|---:|---:|---:|---:|
| January and February | 36 | 216 | 25 | 7 |
| March and April | 32 | 192 | 22 | 5 |
| May and June | 57 | 342 | 33 | 17 |
| July through November, evaluation | 78 | 468 | 60 | 12 |

Development used 80 distinct journals and 750 reports. The final period excluded 1,134 reports from development journals and 536 additional reports with detected development author links. Six selected evaluation reports had incomplete author coverage. Names can miss identities or combine different people. The largest test component represented 15.4% of journals. The sample meets the feasibility criteria, which do not imply adequate statistical power.

The 78 evaluation journals provided 156 observation reports and **312 distinct scored reports**. The same reports recur for three writers, three pairs and two orientations. The 5,616 possible points (72 per journal) count these repeated evaluations. For a single writer or pair the denominator is 1,872. The forced installation check scores W2 alone with 2,808 possible points. Journal is the estimation unit. Each resampling draw selects 60 whole author components with replacement and recomputes the pooled journal mean. All intervals below use the same 20,000 draws. They describe uncertainty over journals conditional on the trained functions and proposed pairs.

## Endpoint and trajectory

| Checkpoint | Correct per 100 | Change from parent | Writer 1 / 2 / 3 | Proposal 1 / 2 / 3 |
|---|---:|---:|---:|---:|
| G0 | 84.972 | | 84.94 / 85.04 / 84.94 | 83.49 / 87.50 / 83.92 |
| G1 linked | 84.722 | -0.249 | 84.62 / 84.78 / 84.78 | 83.44 / 87.50 / 83.23 |
| G2 linked | 84.918 | +0.196 | 84.78 / 84.99 / 84.99 | 83.71 / 87.82 / 83.23 |
| G3 linked | 84.918 | 0.000 | 84.78 / 84.99 / 84.99 | 83.71 / 87.82 / 83.23 |
| G1 reassigned | 84.811 | -0.160 | 84.78 / 84.88 / 84.78 | 83.65 / 86.70 / 84.08 |
| G2 reassigned | 84.615 | -0.196 | 84.51 / 84.29 / 85.04 | 83.76 / 86.32 / 83.76 |
| G3 reassigned | 84.366 | -0.249 | 84.24 / 84.19 / 84.67 | 84.03 / 85.31 / 83.76 |

| G3 linked minus | Percentage points | 95% interval | Journals better / worse / tied |
|---|---:|---:|---:|
| Frozen G0 | -0.053 | -0.595 to +0.551 | 15 / 13 / 50 |
| G3 reassigned | +0.552 | -0.427 to +1.780 | 19 / 17 / 42 |

Both lower bounds had to exceed zero. Neither did. Dropping one writer at a time gave differences from G0 between -0.107 and 0.000 points. Dropping one proposal pair at a time gave -0.240 to +0.267 against G0 and -0.427 to +1.095 against the reassigned arm. The latter comparison changed direction when the second pair was omitted. Among the 54 journals with no detected cross-journal author links, the corresponding contrasts were +0.051 (-0.617 to +0.694) and +0.849 (-0.489 to +2.263).

The linked slope was +0.004 points per generation (-0.191 to +0.229), compared with -0.201 (-0.500 to +0.060) after reassignment. The slope difference was +0.205 (-0.095 to +0.579). The successive differences in incremental gains were -0.089, +0.392 and +0.249 points. The third minus first was +0.338 (-0.254 to +0.967). These [secondary comparisons](INTERPRETATION.md) cannot separate the effect of generation from the feedback batch.

### Why the third generation stopped changing

All three linked writers returned valid functions identical to their own G2 functions. They changed no admission or restoration decisions. The reassigned writers each changed their admission function and left restoration unchanged. Their policies lost 14 of 5,616 repeated points. The entire increase in the linked advantage in that generation came from the declining control.

A [post hoc count](updates.py) found equal correct counts for the two locators in each pair in 139 of 171 W1 comparisons and 146 of 171 W2 comparisons in the final development batch, counting each journal and pair once. Among 167 reached rollback decisions across the three linked writers and both orientations, 135 had zero immediate difference. Retaining an earlier function was explicitly permitted. These observations indicate sparse discriminating feedback. They do not establish why the model retained a function or whether retaining it was optimal.

## Which decisions helped

Relative to G0, the final linked policy changed 257 of 1,404 first decisions. A newly accepted proposal replaces a rejection, and a new rejection replaces an acceptance. The immediate difference uses W1. The carry column includes the resulting W2 difference on the same cases. When both policies installed, only a changed second decision can alter W2.

| Change from G0 | Cases | Helped / harmed / tied immediately | Immediate points | Carry to W2 |
|---|---:|---:|---:|---:|
| Newly accepted | 53 | 11 / 11 / 31 | +1 | -5 |
| Newly rejected | 204 | 30 / 18 / 156 | +9 | +3 |
| Newly restored after both installed | 63 | 7 / 15 / 41 | -11 | 0 |
| Newly retained after both installed | 0 | 0 / 0 / 0 | 0 | 0 |

First decisions and their downstream consequences gained eight repeated points. Additional rollbacks lost eleven. The total fell from 4,772 to 4,769. When both rules were forced to install first, the W2 score fell from 2,420 to 2,400. This latter loss includes decisions that were never reached under the actual policies.

Replacing the admission function alone gave 4,783 and replacing only restoration gave 4,761. Averaging over the two orders of replacement attributed +9.5 points to admission and -12.5 to restoration. This [second decomposition](DIAGNOSTICS.md) already allocates the interaction. The action and function decompositions answer different questions and should not be added together.

| G3 linked action | Count | Helped | Harmed | Tied | Net immediate points |
|---|---:|---:|---:|---:|---:|
| Install | 1,064 | 128 | 122 | 814 | +1 |
| Reject | 340 | 55 | 49 | 236 | +1 |
| Restore after installation | 276 | 34 | 45 | 197 | -17 |
| Retain after installation | 788 | 69 | 55 | 664 | +13 |
| Restore after forced installation | 513 | 66 | 63 | 384 | -3 |
| Retain after forced installation | 891 | 84 | 81 | 726 | -3 |

Each row compares the chosen method with its alternative on the next two reports. Two-point changes are possible. A tie does not imply the same reports were answered correctly. Rejection locks the original method for W2 and creates no second decision. The forced rows describe a distinct comparison on common opportunities.

## Fixed selectors

| Policy | Correct per 100 | Install % | Restore if installed % | Restore if forced % | G3 linked minus policy, 95% interval |
|---|---:|---:|---:|---:|---:|
| Never install | 84.669 | 0.0 | undefined | 0.0 | +0.249 (-0.351 to +1.037) |
| Always install and retain | 84.669 | 100.0 | 0.0 | 0.0 | +0.249 (-0.351 to +1.037) |
| Latest correct count | 84.776 | 11.3 | 20.8 | 12.6 | +0.142 (-0.508 to +0.870) |
| Latest lower Brier loss | 84.669 | 22.4 | 20.3 | 20.3 | +0.249 (-0.281 to +0.919) |
| Latest count to install, cumulative count to restore | 85.096 | 11.3 | 1.9 | 17.7 | -0.178 (-0.823 to +0.516) |
| G3 linked | 84.918 | 75.8 | 25.9 | 36.5 | |

Reversing both initial orientations makes always and never installing equal in aggregate by construction. The cumulative count comparator had the highest observed score. No fixed comparison excludes zero. The experiment gives no basis for installing a new default.

## Requests and failure accounting

All 27 single-turn calls returned valid numerical objects, including the three unchanged final rules. The local Codex runner requested `gpt-6.3-astra` at `ultra`. None of the receipts independently reported the served model, reasoning level or monetary cost. The 108 reconnections were transport events within calls. No failed submission was replaced. The two revision arms had equal opportunities, 720 seconds per call and the same 8,000-character answer validation limit. Their actual token totals differed by 654.

| Stage | Calls | Input | Output | Total | Reconnects |
|---|---:|---:|---:|---:|---:|
| Locator authors | 6 | 85,736 | 2,613 | 88,349 | 24 |
| Shared G0 | 3 | 43,422 | 5,659 | 49,081 | 12 |
| Linked revisions | 9 | 137,164 | 19,574 | 156,738 | 36 |
| Reassigned revisions | 9 | 137,153 | 20,239 | 157,392 | 36 |
| All | 27 | 403,475 | 48,085 | 451,560 | 108 |

The 13,056 cached input tokens and 44,960 reasoning output tokens are included in the totals. The shared G0 calls are counted once. [Per-call counters](resources.json) use null for unreported costs. The archive excludes raw replies and private receipts. Three sessions using one requested model do not provide evidence about transfer to another model.

## Reproduce the result

Use Python 3.12 or 3.14 with the standard library in this directory and preserve LF endings. No network or model calls are needed.

```sh
python -B -E -S -W error -m unittest discover
python -B -E -S -W error portable.py 807d72607aec8daf5135bacd1a9e1235e81beea0e5a1948f89be4d64314cc22f
python -B -E -S -W error accounting.py
python -B -E -S -W error stability.py
python -B -E -S -W error updates.py
```

| Program | Expected final SHA-256 |
|---|---|
| Decision replay | `780ab54b1f9a21e98c40b9c3e05ee216c5763931b1c0ac0bf43d5bd341c6813c` |
| Accounting | `161fbbfb78077950366da1a7b161793d13ebf7ce3628a06508552880fa48aede` |
| Paired interval check | `fdf2f3c08d04423beec6e276cf7fe06b4bbe22a099db1bb2cf338beb90738193` |
| Update description | `ec1598aac64e13654876924fbeed97fff47629a8c9e4229f603eaeb7cacebf14` |

The [numerical archive](study.json) contains four panels of journal-level two-report sums, proposal parameters, writer coefficients and request digests. In each panel the dimensions are journal, proposal and window. A window stores correct and abstention counts for each locator followed by the signed difference between their summed Brier losses in trillionths. This preserves every input to the decision functions without disclosing absolute losses. It does not reconstruct article-level labels. The public replay rebuilds the feedback and checks all 21 decision writer request digests against the saved projections. It then checks [the outcome tables and decision changes](analysis.json) byte for byte. A second implementation checks physical method choices independently of the primary event generator. The public archive cannot authenticate the provider or replicate its stochastic generation.

The initial command-line entry point passed the argument list in place of the study digest and stopped before scoring. The corrected entry point is covered by a subprocess test. The numerical inputs and analysis checksum are unchanged. Local development records retain both failed command invocations. The failure concerned reproduction of the archive and did not require another model call.
