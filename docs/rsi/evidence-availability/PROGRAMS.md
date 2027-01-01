# Revising a procedure after a completed trial

We want to distinguish three possible improvements. A new proposal may be a better predictor before any local observations. A new program may gain more from four observations. A new reviewer may make better choices between a change, its predecessor and an unchanged procedure. We assess these possibilities separately on the [same journal groups](ALLOCATION.md).

## Whole programs

A program specifies six functions in the bounded numerical [Scientist language](../../../src/agent/scientist/evidence_lab/audit_policy.py). The writer can change the variables, coefficients and pairwise interactions in any of them. It can invent adjustments outside the list of conventional estimates. A program has no access to the service or the evaluation labels at the moment of a decision. [The interpreter](../../../src/agent/scientist/evidence_lab/forecast_review.py) accepts only finite integer inputs and no external instructions.

* The initial formula (`rank`) generates a correction to the basic probability using the eight citation features and contrasts with the richer, binned and pooled estimates. The corrected estimate is the cold forecast.
* The second function (`probe`) generates a further correction using earlier errors of the cold forecast in this journal. The adjustment is zero before the first lookup. It can change in magnitude and direction after each observation.
* Two scores (`install` and `restore`) compete with keeping, which scores zero. Only a strictly positive score permits a change. An exact tie favors keeping and then installing. Withdrawing a change pops exactly one version. Installing adds one complete version including its own procedure for reviewing the next offer.
* After observing a result, `update` assigns credit separately to a proposal and a possible return. It can distinguish enacting a loss from declining a gain. Earlier decision records are interpreted using the current reviewer's rule when authority changes. An unavailable action receives no new evidence.
* The program's `select` function determines the priorities of earlier decisions for the next edit. This function affects the writing process. It cannot alter a forecast already placed.

The [writing instructions](writer.md) specify every input, clipping constant and unit. A coefficient of 100 on a unit signal adds one probability unit to a forecast. Use nearest-thousandth arithmetic throughout with ties away from zero, except that the competition between scores and the selection of examples use unrounded sums of products. Probabilities are clipped after each of the two corrections. A forecast on a completed support record is reconstructed with its own earlier prefix even if a proposed version was written much later.

## What varies across writing histories?

Use 12 blocks. Each starts with a single new G1 written from a common reference rule, the same mathematical description and summaries from the supplements fitting groups. One shared call per block gives all three continuations the exact same draft. G2 through G5 are four further writing opportunities for each continuation. The author edits its own latest valid draft and can see its complete proposal history. This is the development history. In a separate sequence on each journal, the acting reviewer can decline the very same draft. This keeps the record of proposals separate from the sequence in use.

Before each of the four new edits, replay the current draft and the program history on the next unused teaching wave. Compute forecasts from four support lookups and obtain losses on the four subsequent citations. In the common comparison the current draft reviews the [four conventional offers](FORECASTS.md). In a second comparison start from the supplied reference program and offer the block's G1 through its latest version, in order, after successive support lookups. Once offers run out, a return remains available if a predecessor exists. Each accepted change transfers control. At every step decisions precede the next outcome. Replay the true past for decisions in all three conditions.

We change the report supplied to the next authoring call.

| Report | How the review is graded |
| --- | --- |
| Paired | Use the actual flag or flags from the next observation or final set in this journal. |
| Displaced | Shift the journal that supplies the grading outcomes by a nonzero circular offset. Preserve the complete set of outcomes at each step, the number of forecasts and the alignment of outcomes across alternatives in each comparison. |
| Withheld | Supply the same reference summaries, instructions, proposal history and update opportunity without the wave report. |

The offset is one plus the integer represented by the [ordering digest](availability.py) for `shift`, the zero-based block and the incoming generation, modulo the number of journals minus one. Use a single offset for the full wave, including both kinds of review. Outcomes in the teaching wave are available for this transformation only after all decisions on the wave have been made. Program states reflect genuine observations before a choice. Displacement breaks the link between forecasts and the later grades shown to the writer. It does not eliminate learning within a journal. The withheld comparison also changes the amount of information supplied. It cannot isolate the specific value of pairing.

For each report aggregate terminal forecast losses, paired score differences, counts by kind of choice, and associations between numerical signals and realized errors or gains. Supply eight decisions chosen by the current selection function across the two types of review, using at most one per journal. Score one entry for each available alternative with its observed or displaced credit, break ties by an independent digest and retain the eight highest priorities. Shared summary counts and parameters are computed once per fitting sample. All example values are numeric. No identifiers or task texts enter the messages. The treatment label, block number and final assessment data are absent.

A decision error here is evaluated after an outcome. A reviewer can choose the better probability in expectation and still incur greater realized loss on one article. We distinguish an enacted loss, keeping when installation would have helped, and keeping when a return would have helped. We also measure regret relative to the best alternative on the realized outcome. These are retrospective costs, without a claim that the best alternative could always be identified beforehand.

## Assessment

On previously unused groups, evaluate each generation's fresh conditional forecast, its cold forecast and its decisions on common menus, starting over each time. The first four articles supply support in their original order. The later four never update the programs. In the test of the full sequence, G1 starts in control and G2 through G5 are offered once each after lookups 1 through 4. A program that loses control no longer decides whether to admit its successor. A return restores the previous forecasting and reviewing functions. Freeze all scores and decisions on assessment inputs and verify them independently before comparing with the later outcomes.

Treat a failed edit as a missing offer. Carry the previous draft for the next authoring call and the standalone forecast and reviewer tests. G1 failures fall back to the supplied reference. Record attempts even when no program is obtained. A failed delivery that prevents equal allocation stops the confirmatory study. Do not retry an invalid response, select a preferred block, or discard a journal that supplies no reversal opportunity.
