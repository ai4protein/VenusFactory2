# How much information can four earlier lookups provide?

Each [journal group](ALLOCATION.md) supplies four successive lookups, followed by four citations with unseen flags. The program forecasts a positive flag. The cost on a citation with outcome y is (p − y)². The estimate p is rounded to a thousandth and restricted to [0.01, 0.99]. Independent runs start without journal history. The lagged records are earlier by the recorded publication dates. All flags come from the collection snapshot.

## Fitted forecasts

Fit separate reference models for each task using all eight observations in each fitting group. The writing experiment can see results for supplements only. The text models will be fitted after writing. The four fixed predictions for an article are as follows.

1. A basic logistic regression uses title length and the number of byline strings.
2. A second logistic regression uses all eight numerical attributes. Both minimize the sum of Bernoulli negative log likelihoods plus twice the squared Euclidean norm of the non-intercept coefficients. We solve the penalized score equations by Newton steps. An independent fit and a numerical residual check are required.
3. A binned estimate groups byline counts as 1, 2–4, 5–8 and 9 or more. Each group estimate includes 16 additional observations at the fitted pooled rate.
4. The pooled probability is (S+1)/(N+2) where S is the number of positive flags among N fitting citations.

The title and byline are available in the initial citation. Use alphanumeric tokens from the title after removal of markup, Unicode compatibility normalization and case folding. Let W count tokens, L count alphanumeric characters and A count nonempty comma-separated byline entries. A group name can be a single entry. Clip every signed quantity to [−1, 1] and round to thousandths, taking half steps away from zero.

| Input | Numerical value |
| --- | --- |
| e | (W−14)/14 |
| f | (A−8)/8 |
| g | (L/W−6)/4 |
| h | Fraction of title tokens containing a digit, multiplied by four |
| i | Indicator for a colon or question mark in the title |
| j | Indicator for a non-ASCII character in the title |
| k | Recorded year minus 2024 |
| l | Indicator for a non-ASCII character in the byline |

No identity, institution, access link, identifier prefix, journal name, citation count, title term or molecular property reaches the program. We use the exact pooled rate when fitting comparators. We round only the final probabilities passed to a decision rule.

## Conventional use of the four lookups

For t completed lookups of which s are positive, the two updating comparators return

```text
(s + k P) / (t + k)
```

Here P is the pooled probability and k is a prior sample size. The first uses k = 2. The second estimates k from the fitting journals. For J journals let Z be the total fraction of ordered, distinct pairs in the same journal that are both positive, computed as sum over journals of S_j(S_j−1) divided by 56J. With the raw mean p = S/N, estimate the within-journal correlation by (Z−p²)/(p(1−p)). Bound this estimate between 1/65 and 4/5, then take k = (1−ρ)/ρ. This empirical Bayes comparator tests how far a simple adjustment to the journal mean can go.

## Common review decisions

All reviewers face the same four comparisons in each journal. Start with the basic regression. Offer the richer regression, binned estimate, fixed update and fitted update in cyclic order, rotating the list by the zero-based journal position within the role modulo four. This balances presentation order without using outcomes. Present the most recent installed predecessor whenever it exists. The path that supplies menus selects the smallest total error on the completed prefix. Ties favor keeping, then installing, then returning. Programs that advise on this path can learn from the outcomes of their own earlier choices but cannot change the comparison sets. In the separate test of complete programs, the choices change the actual stack.

At comparison t, score each method on all t earlier lookups in that journal. Use only preceding outcomes to generate each past forecast. A choice at t = 1, 2 or 3 is graded on the next lookup. A choice at t = 4 is graded on the mean loss on the last four articles, with no intervening update. This keeps decisions at the four stages distinct from the four terminal predictions.

## Checks before writing

Require at least 32 outcomes of each class in the supplements fitting sample. In each of the four teaching waves require at least eight outcomes of each class. Keep the entire set of assigned groups, including journals with uniform coverage. Do not condition on which option wins in a journal.

Measure the opportunity for an error by comparing each available change with keeping on the next outcome or terminal mean. Require at least six distinct teaching journals with a potential harmful installation, six with a missed benefit if a proposal is refused, six with a potentially harmful return and six with a beneficial return. Each direction must appear in at least two waves. Count a difference only if its magnitude is at least 0.001 Brier units. This is a check for variation above tiny rounding differences. It is not a test of effect size. Report actual mistakes made by the conventional reviewer separately from the alternatives that could have produced a mistake.

Failure of any check ends the writing experiment before model requests. Do not revise the comparators, change the ordering to produce a reversal or count the same journal several times toward a minimum. Report one aggregate decision about feasibility before authoring, without using any assessment outcomes to design the experiment.
