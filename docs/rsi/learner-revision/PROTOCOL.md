# Does an update improve the procedure that learns on the next journal?

## Scope and independence

Use only the [development summaries](../venue-editor/development.json) of the earlier [study of bibliographic indexing](../venue-editor/DESIGN.md). All 360 journals and the two predictors were previously examined. This study can diagnose whether a future test could distinguish a better learning procedure from a better starting prediction. It cannot provide new independent evidence. No other partitions, future years, private inputs or external requests enter this check. No procedure may be promoted to a live service.

Each procedure maps calibration evidence F from 12 papers into a correction of the assigned topic prominence forecasts on 12 other papers from the same journal. Each later group A, B or C contains four distinct papers. An earlier editor wrote this mapping directly. Here the object to be evaluated is a function that **changes the mapping** after seeing successes and failures in other journals. Its output is frozen before receiving F from the target journal. Each revised mapping must then be fitted from scratch on several target journals. At no point may the source procedure write fixed target forecasts.

The two existing predictors, adjusted and title, refer to the same papers. Use both and report each separately. Keep all blocks, average blocks within each journal and weight journals equally. One Brier basis point is a gain of 0.0001 in mean squared probability error. A reduction in absolute loss is necessary for improvement. Any increase in sensitivity to deleting or misassigning evidence is insufficient on its own.

## Development allocation

Sort zero-based journal positions by the SHA-256 of the ASCII string "learn-revision-v1/" followed by their decimal position. The first 60 fit a strong common reference for each predictor. Divide the next 300 into 50 groups of six. Each group's first three journals are the source for a single algorithm revision. The last three are its targets. No journal crosses groups. For specificity in a later pilot use five successive groups of ten sets, keeping each set of six together. In preliminary checks across all 360 journals, an independent calculation of the simpler quarter-local to quarter-pooled substitution found both signs of C for each action under both predictors. No source fits or grouped comparisons entered that check. This initial feasibility analysis uses **all** the development data and cannot become a held-out evaluation.

## Inner learner

For each of the three strata and a given F, calculate the local optimum d and pooled optimum m as in the previous study. Both use the linear coefficient divided by twice the quadratic coefficient, summing coefficients over the two halves of F and also over strata for m. Set a ratio to zero when curvature is absent and clip it to [-2,2]. Let u and v be the two separate half estimates of d. Put h=d/(1+|u-v|). At zero local curvature all three features are zero. The parameter vector w defines a learner with correction w1 d + w2 m + w3 h, clipped to [-1,1]. The same w learns different corrections from each target F. Record the number of distinct corrections per revision and the outcomes for each target. An empty F makes the correction zero. This identity makes any apparent learning advantage over an empty F mechanically dependent on the absolute score. Do not count it as additional evidence.

Calculate each correction to four decimal places by exact nearest-even rounding and each half period's gain relative to the original unedited predictor to billionths, with ties away from zero. Use the archived linear and quadratic coefficients as integers. The gain for correction z in a single stratum is L z - Q z^2. Round the sum over strata once per half. Use exact arithmetic also for the averages. Retain a quarter-local reference (1/4,0,0) throughout, alongside the uncorrected predictor. The code in the previous study obtained its corrections using binary floating point. Quantify any rounding disagreement with its quarter-local calculation.

## Learning the reference and revising it

Fit w on all blocks of the 60 reference journals only. Across strata use the mean L and Q in the six scoring halves conditional on each block's F. With feature column f=(d,m,h), average the sum over strata of L f and of Q f f-transpose first over blocks and then over journals, in ordinary Brier units. Call the results r and H. The penalized least-squares solution centered at a vector t is

    w = (H + lambda I)^(-1) (r/2 + lambda t).

This objective ignores the final clipping and rounding in scoring. Clip each fitted coefficient to [-1,1] and round it to millionths, nearest even. For the common reference use t=(0,0,0), lambda=1/1000. Freeze this vector before analyzing any of the other 300 journals. For a source revision use t equal to the common reference and lambda=1/100, with r and H computed only on the three source journals. This is the main statistical comparator. Use additional source strengths 1/1000 and 1/10. Retain zero revision, quarter-local, quarter-pooled (0,1/4,0) and zero correction as separate controls.

## Causal contrasts available offline

Use identical proposals and previous procedures on the three targets, with each target beginning afresh. Measure gains **relative to the common reference refitted on the same F**. Use A, B and C averaged over halves and blocks within each target. The reference decides to try a revision if A>0 and to retain it if A+B>0. A refusal earns zero, withdrawal B/2 and retention (B+C)/2. The maximum legal gain after seeing all outcomes is max(0,B,B+C)/2. Report the gain on C under forced retention, realized gain and opportunity separately.

For each source revision compare actual evidence with both nonidentity cyclic reassignments of F across the three **source** journals. Preserve journal weights and original scoring windows. To accommodate differing numbers of blocks, assign the donor journal's full distribution of F to every block of the receiving journal by averaging over the Cartesian product. Include a self-pairing control using the same product within each journal. The contrast with this control holds the averaging scheme constant. Do not ascribe to journal identity an effect due to loss of the original pairing of blocks. Report both shifted controls individually. Contrast with no source update as well.

For a distinct test of **target adaptation**, keep the true source revision fixed and perform the same within- and across-journal product on each trio of targets. Refit both reference and revision on each assigned F. Average gains within target before deciding. The same target outcomes score all contrasts. Never pool the two predictors, shifts, blocks, or repeated measurements as independent observations.

## Criteria before generation

For the main statistical revision in each predictor require all six combinations of the three actions and both strict signs of C in at least three different groups of six. Also require at least one strictly positive and one strictly negative B and C in each successive set of ten groups. Require at least 40 of 50 groups with different target predictions for at least two journals under the same new vector, judged on the first block of each journal. Report the direction and magnitude of the paired controls even when the opportunity check fails. A source revision with adverse mean performance cannot serve as evidence of improvement.

These criteria test only whether the experimental setup could reveal errors in both directions. They give no assurance of power, model competence or later opportunities to judge another revision. If support fails, retain the failure and do not run writers under this design. Even if it passes, require a separate design and source lock for model generation, a common set of judged proposals, tests of replacing the reviser itself, independent review and new samples for any claim of transfer. No model invocation is part of this check.
