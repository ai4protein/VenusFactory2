# Can earlier programs spend a fixed review budget more effectively?

## Primary comparison on new articles

Use all frozen review rules G0 through G4 from the [preceding
experiment](../program-review/README.md), including both controls,
all three lines per arm and their original arm assignments. No new
request enters this comparison. Validate the earlier method signature,
all request receipts, input and output accounting, lock and active
versions. The earlier 36 calls constitute one set of authors. Count
their tokens once across studies. The input to each rule remains ten
features without outcomes from the last four papers.

Retain the nine menus from the earlier evaluation. Each menu offers
three whole programs from a single previous submission sequence.
These programs are known. Articles, including those used to refit
the two title models, must pass [the overlap check](sampling.md).
Use the original support panel to fit the three candidates, the same
older development set to fit the fixed ridge comparator and the
original two index flags. This holds the review problem fixed across
publication periods. Keep the support prior for candidate inputs.
Measure changes in the availability of discriminating decisions in
each period. A later publication date does not make a retrospectively
queried indexing flag a prospective outcome.

## Common intervention on action counts

Each journal has a budget of seven keeps, one installation and one
restoration. The audit winner in the preceding study chose 749, 89
and 125 of the 963 menus. The nearest integer composition per nine
is 7, 1 and 1. This is a controlled experiment on the *placement*
of decisions. It can require negative-score switches and therefore
cannot be used as a production rule.

For each reviewer, maximize the sum of its nine chosen scores under
the exact budget. Use signed integer millionths and keep score zero.
All methods receive the same order. To avoid always favoring a
particular program at ties, permute the nine menus separately in
each journal by sorting their zero-based indices by SHA-256 of
transfer-menu/, the journal digest, / and the decimal index.
Use the lexicographically first maximizing vector in this order with
keep, install, restore coded 0, 1, 2. Check the optimum independently.
Publish the permutation, choices and anonymous data. No identifier
or text is an input to a decision. Original menu positions identify
the earlier offer stage for subgroup summaries.

Compare the matched arm with the reassigned and absent arms. Also
compare with the audit winner (shared G0), the gain less one audit
standard error, ridge regression, and a uniform random allocation
with exactly the same counts. The last expected loss is the sum of
the quota-weighted mean losses of the three actions, divided by nine.
Compute the retrospectively optimal allocation exactly under the same
counts, after decisions are committed. Report the regret to this
attainable loss. Include all journals and all equal losses.

Two secondary analyses use (1) the exact counts of the unconstrained
G0 reviewer in that journal for every competing rule and (2) completely
unconstrained scores. The latter reproduces the original decision
environment. Include always keep, install and restore in that environment.
For each, separate gains from always keeping into the gain at uniform
assignment given that reviewer's observed counts in that journal and
the additional gain over that expectation. In the fixed budget analysis
the first term is identical across reviewers by construction. Check
the decomposition with integer numerators. Show absolute errors and
choice counts as well as benefits. At equal counts, assignment changes
can couple several decisions. A one-action loss is descriptive.

## Inference and failure

One complete journal per independent allocation, including all nine
choices, two endpoints and three writing lines. Average within journal
before taking the mean over journals. Use a paired journal bootstrap
within each period with 20,000 resamples (Python random.Random,
seeds 41137 and 41138 for earlier and later publications). Preserve
all integer sums through resampling. Interpolate sorted values at
19999 times 0.05 / 20. Ten directional contrasts in each of two
periods share the family. Report each line, each leave-one-line-out
mean and the range of leave-one-journal-out means. These limits
condition on authoring, training and the menus. They do not quantify
variation across new independent model runs.

The ten gains are four adjacent matched changes, the total matched
G0 to G4 gain, the difference in G1 to G4 improvement over each
authoring control, and the matched G4 gains over the three additional
budget-constrained baselines. Gains measure Brier loss reduction times
10,000. Require all lower limits positive in each window and require
both G1 to G4 control contrasts to be positive after omitting any one
line. Also require at least 1 unit of gain over G0, positive G4 gains
over the final reassigned and absent rules, and positive G0 to G4
gain after excluding each of the three earlier offer stages in turn.
Stage exclusions describe subsets of the original decisions and do
not trigger reallocation. Require at least 64 journals in each period
and 20 journals where the best and worst budget-feasible mean loss
differ by at least one unit. Report failures even when support is
insufficient. Low precision cannot establish absence of an effect.

The unconstrained G4 rule must additionally gain at least 1 over
keeping and G0 and beat always install, always restore, shrunk audit
and ridge before claiming operational improvement. A positive allocation
test alone cannot establish sustained learning, a successful autonomous
approval mechanism or better proposal generation. No single contrast
changes the decision to write new rules. Held data for independent
new authoring remain separate.
