# What can a delayed audit of an entire program teach?

## Claim under test

After a proposed code change, is there enough evidence to learn when to
install the proposal, keep the active program or restore the most recently
displaced program? A program maps two labeled support pools and four
rankings of a target pool into a pair of articles. Inspect the choice of
**program**, distinct from any choice of ranker made by the program. The
endpoint is the number of selected articles with the indexing flag, from
zero to two. Use [the allocation fixed before collection](sampling.md)
and [the recovery rule](acquisition.md). This is an opportunity and
transfer study on development journals. It cannot establish improvement
in a new author or evaluate the effects of an action on future proposals.

## Frozen alternatives and units

Use all nine [archived lines](../revision-calibration/programs.json), in
file order, reconstructing the exact program stack from every past move.
Require the installed program to match the recorded one after each move.
Take all three-way menus before G2, G3 and G4. Verify three distinct
programs and retain repeated menus and tied outcomes. All three receive
the same support, unseen target ranking and two reads. The original moves
were made on another task. Transferring those moves is a reference, not
a decision informed by this sample.

Order journal groups by the assigned digest and articles within them as
specified by the roster. Fit the four title rankers on all eligible fit
articles in the fixed order. No refitting by group. Partition each
development journal into consecutive nonoverlapping blocks of 24. Leave
incomplete tails unused. The first eight records provide initial support,
the next eight check it and the last eight are targets. Count tied date
boundaries, including the number of groups with strictly increasing
boundary dates. Break same-day ties by the predetermined article hash.
This does not recreate a prospective information timeline.

Score **every** menu on every block. For a count of independent sources,
count distinct journal groups, neither decisions nor calls. For yield,
weight journals equally, then blocks equally within a journal and then
menus equally. Retain three distinct levels of agreement: identical
unordered article sets, identical hit counts and a unique best option.
For each action report sole wins, strict losses to the best alternative,
and sole worst cases. A harmful install or restore trails keeping. A
harmful keep misses a strictly better alternative. Record regret relative
to the best available action including ties. Show counts of opportunities,
the subset exercised by archived moves and how many distinct journals
support each. Also calculate the most that a perfectly informed choice
could add to keeping, to the best constant action and to the best constant
choice per menu. These are descriptive ceilings with hindsight.

## Can the feedback actually be perturbed?

Every block appears once in each of two *separate* designs. The first uses
one menu, selected by the smallest SHA-256 of ASCII
`ordinary/{journal}/{block}/{menu}`, with zero-based decimal positions.
The diagnostic design uses the menu with the most distinct unordered
pairs, then the greatest sum of pairwise substitution distances, then the
same hash. A substitution is one article absent from the other pair.
Neither uses a terminal judgment. Do not combine these two designs or
promote the diagnostic to the primary design.

Compare two schemes for reassigning complete payoff triples. First require
the same historical menu. Second pool menus by the archived action alone.
Both also require identical counts for all eight possible pair-membership
patterns among the eight target articles. This guarantees an assignment of
binary flags giving each reassigned triple on the receiving pairs. Rotate
the ordered entries in each stratum forward by the largest journal
multiplicity, modulo stratum size, without crossing the study boundary.
Count only cross-journal changes as effective. For strata with a dominant
journal also show the maximum number of rows that can have different
donor journals. A singleton never changes. No terminal side channel,
such as component ranker returns, is supplied.

Count changes in triple, relative gains, signs of gains over keeping, set
of optimal actions, and mistakes made by the historical choice. A mistake
here is any positive regret. In a separate check compare observable
conditional totals by menu, the three pairwise distances and the signs of
differences from keeping in pair agreement with the four rankers. Report
how many bins change in total relative gains. A within-menu reassignment
cannot affect a prompt containing only unweighted menu averages. Check
that invariant directly. A pooled reassignment can change the apparent
quality of a menu and answers a different question.

## Predictive control and stopping rule

Use leave-one-journal-out prediction on the full menu panel as a diagnostic
with more feedback than either single-menu design. Fit two regularized
least-squares functions for gains over keeping. Give each training
journal total weight one. Use an intercept with penalty 0.01, one-hot
menu effects and shared features with penalty one. Shared features are
the three substitution counts divided by two, two ranker agreement
differences divided by eight and two indicators that the option is the
original starting program. Use paired gains on identical support. Choose
a positive predicted gain or keep, breaking ties in order keep, install,
restore within 1e-10 of the maximum. Include an intercept-only rule, a menu-only rule and an
additional starting-version reference using G0 on every block. Report
the mean difference from keeping, range over single journal deletions
of already scored differences and comparisons to each fixed ranker.
No significance tests, search over hyperparameters or selection for
publication. Cross-validation describes predictability on this set, not
causality or independent agent improvement.

Before funding a new same-menu history experiment require in the ordinary
single-menu design at least 24 journal groups, at least eight distinct
journals with sole wins and eight with harmful choices for **each**
action, eight with an actual archived mistake of **each** kind, at least
eight journals where the same-menu rotation changes the optimal set,
and eight changed conditional bins. Require a mean oracle gain over the
best fixed role of at least 0.02 hits per block, one additional marked
article per 50 pairs. These are minimum information requirements chosen
for design, not tests of effectiveness or proof of power. Failure leaves
later transfer data closed. Do not repeat the experiment with more
authors to compensate for a lack of independent opportunities.
