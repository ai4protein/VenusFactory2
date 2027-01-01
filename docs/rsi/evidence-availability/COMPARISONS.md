# Comparisons on unseen journal groups

## Questions

Does feedback from earlier journals improve the ability to learn from four lookups in a fresh journal (RQ3)? Does it improve the choice between keeping, accepting and returning on the same alternatives (RQ4)? We also ask whether transferring authority along with a new forecast helps the whole procedure. A gain on the original task without transfer, or a better standalone proposal without better decisions, supports a narrower conclusion.

The [two outcomes](QUESTION.md) are analyzed separately. Supplements use fresh journals on the writing task. Text uses a second metadata field on separate journals, with its own supervised reference fits and no authoring on that field. Each writing block and journal group has equal weight within a task. A block means one shared G1 and its three histories. The unit for article sampling is the journal group. The four terminal outcomes and repeated decisions within a group are dependent.

## Scores

Use mean Brier loss throughout. The terminal set comprises four articles in each journal after a four-article support sequence. The numerical unit for stored losses is one millionth. In comparisons a positive contrast favors the putative improvement.

* **C** is terminal loss of a draft without its conditional correction. **D** is terminal loss of the same draft after the four support flags. **A = C − D** measures improvement from those flags in this journal. Report C as well as D so that loss of cold performance cannot masquerade as improved learning.
* **J** is the mean of the four realized losses on [fixed menus](FORECASTS.md). Give each decision equal weight. The fourth decision contributes the mean of four terminal costs. Subtracting the lowest loss on each fixed menu gives regret and leaves contrasts between reviewers unchanged.
* **E** is terminal loss with transfer of review authority. **F** keeps the G1 reviewer and credit rule on the same proposed versions. **P** chooses by the least loss on the completed support prefix. In each process, accepted versions can change future alternatives. At checkpoint g, offer versions G2 through g in their original slots and no later ones. Complete all four decisions, including the option to return when no further version arrives. This comparison changes the number of offers across g. It cannot by itself identify an improved ability to learn.
* **K** and **B** are the terminal losses of the fixed and empirical Bayes adjustments. Include the basic regression, rich regression, byline bins and pooled prior. Never use a test label to fit them. Include a reviewer with credit clamped to zero and a full sequence with the conditional correction disabled as mechanism checks. A frozen or altered replay uses the original proposals. It cannot identify which proposals an author would have written after such a change in the writing loop.

At the four common comparisons and in the full sequence record the alternatives, previous stack, acting reviewer, choice, realized support or terminal costs, gain of the best available change and loss relative to the action with the smallest realized cost. Report installations and returns over their available opportunities, and keeping over all decisions. Count wrong installations and returns when the enacted action costs at least 0.001 more than keeping. Count false refusals and missed returns when keeping costs at least 0.001 more than the respective change. The two kinds of missed change can coincide. Also report continuous gains and regret without thresholding.

## Criteria for interpretation

The following contrasts are set before evaluation. Orient the paired condition's learning scores upward as A, −D and −J. For each of the three scores calculate the following on each task.

1. Compare G5 with G1, and with G5 under each of the displaced and withheld reports. For each of the three comparisons require an estimated increase of at least 0.002 and a lower interval endpoint greater than zero.
2. Fit the slope over the five generation means using coefficients (−2, −1, 0, 1, 2)/10. Require a positive lower endpoint. Require a positive lower endpoint for G5 minus G3 as a separate test of late improvement.
3. Compare all four adjacent generations. For each change require a lower endpoint above −0.002. This rejects a loss of that size while allowing a plateau within measurement precision.

For RQ3 require all A and −D comparisons and exclude a deterioration in C of 0.002 or more between G1 and G5 using the upper endpoint for C5 − C1. [The historical decline after G3](../return-evidence/AFTER_G3.md) motivated the late contrast. If A improves while C deteriorates, report the decomposition. For RQ4 require all −J comparisons. Report opportunity counts and realized costs by action. Do not infer improvement for a particular action type unless both favorable and unfavorable alternatives reach at least 20 distinct assessment journals each on the common menus. A small realized loss from an action can reflect few opportunities to choose it.

For the procedure in use require the paired E at G5 to beat E at G1, E at G3, E at G5 in both other arms, and F, P, D, K and B at the last checkpoint by at least 0.002 with a lower interval endpoint above zero in each case. D here means installing the latest valid draft without review. This comparison tests whether active revision adds value beyond a good proposal or simple conditional estimation.

The margin 0.002 equals 0.8% of the 0.25 cost of always forecasting 0.5. It is a planning convention for this experiment. It does not measure a change in research productivity or a clinical benefit. Require the corresponding criteria on both tasks for a transfer claim. A claim covering learning, decisions and use of the complete procedure requires all three sets of criteria. Do not count isolated passing contrasts as evidence of a successful family. The rules do not authorize a production change.

## Uncertainty and robustness

Report two-sided pointwise 95% percentile intervals from 50,000 paired crossed resamples on each task. Draw 12 writing blocks with replacement and independently draw the observed number of journal groups with replacement. Retain the Cartesian product, keeping all arms, action histories and generation scores paired. Use NumPy PCG64 with seed 290041 on supplements and 290042 on text. Draw the matrix of block indices first in row-major order and then the journal indices, both as 64-bit integers. Use linear quantile interpolation. These intervals describe variation across the observed blocks and journals conditional on one fitting sample, teaching history, index, and client. They are not simultaneous bands. No individual contrast is a standalone discovery test.

For each comparison also report the number of blocks with a positive mean difference. Check the G3 to G5 changes and G5 versus G1 with each writing block removed in turn. Describe the same differences after removing journals with shared byline keys across support and terminal articles or with current development material. Report the remaining count, including zero. This sensitivity is descriptive. We do not replace removed records or declare a new endpoint. Summarize exact external failures, program validity, unique functions, realized tokens and reconnects by arm and generation. Do not select the best block, drop invalid edits or substitute an earlier checkpoint for G5.
