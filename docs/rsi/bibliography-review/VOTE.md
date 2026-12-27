# What can be gained by changing one vote?

Exploratory analysis of the public five-generation [development data](RESULTS.md). The original results, aggregate errors and horizon analyses informed the question. This specification precedes computation of the following comparisons. No new sample is used. Keep the same offers, rankings, incumbent paths and scheduled reading slots. No changes to the recorded programs or operational decisions.

## Defining the error

For each four-window comparison let a be the first observation and let b, c, d be the three potential increments. Use raw integer hits. Write q1, q2, q3 for the logged policy's trial, installation and retention votes, including the votes on prefixes it never reached. A vote is 1 for advance and 0 for stop. Charge the three decisions only on the path the original reviewer reached.

The [original accounting](MECHANISM.md) prices advancing at the value V with all subsequent decisions optimal. The three values, starting at retention, are d, c + max(0,d), and b + max(0,c + max(0,d)). This correctly allocates the shortfall from an optimum. The calibration algorithm itself uses refitted downstream votes. It does not use V as its fitting target.

For a one-vote edit the corresponding advances are worth

    W3 = d
    W2 = c + q3 d
    W1 = b + q2 W2.

Flipping a reached vote j changes realized return by (1 - 2 qj) Wj. W cannot exceed V and must equal V at retention. Check both facts and the exact payoff of every flip independently. The effects of separate flips cannot be added. For each reached vote show the original vote, both advantages and both error costs. Tabulate strict sign changes and transitions to and from ties. Give lower and upper votes separately. The upper accounting ends with this offer, without valuing installation in the next year.

## Learning from completed comparisons

Evaluate one memory per submitted program per lower panel in chronological episode order. Do not transfer examples between programs, years, lines or arms. Reset before every panel, including repeated program deliveries. Use all recorded lower comparisons for any delivered program, including a duplicate. A failed delivery keeps its place in the assignment record and contributes no fictitious observations. Keep G1 once. No fitting on the upper votes, which have few predecessors and changing denominators.

For each vote reached in an earlier original path record both advantages, including zero and successful decisions. Use the stage, original vote and the signs of the successive observed differences up to this stage as the lookup key. Predict advance for a positive sum of historical advantages, stop for a negative sum and the original vote for ties or no match. Flip only the first disagreement, then use the unchanged downstream reviewer if still active. No other decision may change. Reveal the current evidence and original vote one stage at a time. Only after a comparison completes can it supply training feedback. Train all alternatives on the same original path irrespective of the actions they suggest.

Compare the original reviewer with four lookup rules. Use W and V with prefix signs. Repeat both without the signs to isolate a general tendency to continue or stop. As an additional matching check, rotate the already available W values forward by one position within earlier reached records with the same stage and original vote. Preserve key order. Match the first key to the last available value. No rotation may use later episodes. Distinguish nontrivial rotations from changes in the sum for a particular key. Treat this as a sensitivity check. It can also change the time relationship. Under identical keys the W recommendation cannot exceed the V recommendation. Check that actual windows assigned after at most one change also respect this ordering.

## Reporting

Export one record per reached original vote for the direct comparison and one per lower episode per alternative. Keep a row for each request including failures. Show how often the alternatives find a historical match while eligible to intervene, how often they change a decision, gains, losses and ties, trial and installation reach, and realized change per hundred scheduled slots. Contrast W with the original, V, the no-sign W rule and rotated W. Show all generations, separately by feedback condition, the linked panel from G3, and the range after deleting one writing line. Lower votes are measured relative to the original lower trajectory, not the subsequent upper selection. Denominators include the initial window. Report the failed delivery separately and restrict cross-rule comparisons to the same delivered offers.

The exercise asks whether a different price for the same past decisions helps correct new ones on a fixed stream. Calibration, later ranking updates, hidden alternatives and later writing remain as logged. No significance test, adoption of a new production rule, inference about independent scientific tasks or attribution of the G3 decline follows from this analysis.
