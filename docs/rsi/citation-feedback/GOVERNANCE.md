# Actions and authority

An installation can change both how an author uses past errors and
how the system evaluates its next upgrade. We evaluate these two
actions separately. Neither action updates production.

## Common decisions

Every program, including the root, chooses among the
[legal retrieval methods](OUTCOMES.md) after zero or four batches.
Compare these decisions with [locked controls](controls.py).

| Selector | Score of an alternative, with zero for keeping |
|---|---|
| root | Initial program after the same adaptation |
| audit | Audit gain d |
| margin | d minus the paired standard error s |
| joint | Origin gain a plus d |
| method | Mean later score of the alternative minus that of the incumbent on adaptation journals |
| pair | Mean later advantage over this particular method when eligible in adaptation |
| ridge | Linear prediction of the later advantage |
| no_return | d for installation, restoration suppressed |

Two more controls always keep or always take the offered method.
Estimate each method mean from its three offers per journal, including
every journal. For pair estimates first average repeated observations
within a journal and then across contributing journals, using zero
when no comparison is available. Ridge uses an intercept, the nine
pre-choice features in [the specification](MEMORY.md) and two sets of
eight method indicators for keeper and alternative. Minimize average
squared error plus 0.02 times the squared norm of all coefficients.
Weight decisions equally, dividing each weight across legal alternatives.
Use the same four batches, roles, rotation and outcome scale as for
the corresponding program.

To compare approval functions on common choices, treat the first
eight selectors in table order as versions. Evaluate their A2-based
retrieval decisions on B1. On each B1 anchor the value of a selector
has four coordinates, one for each six-triple stratum, each a mean
of the six scores for that **one** anchor. The dispersion of these
four means is an input to a decision. They are dependent and do not
constitute four test replicates.

Use the first B1 anchor to compare the initial two selectors and to
assign the keeper and optional predecessor. Use the second anchor to
audit the offer, or the first one again for a reuse control. The
offsets for development are primary. At test, use only the second
set of 24 unordered triples of selectors. Keep the underlying
retrieval challenges primary. Hold the legal options fixed across
all submitted gates. Evaluate the chosen selector's 24 decisions
on B2. This measures the gate on standardized decisions. It does
not measure its ability to pass control to a successful descendant.

## Authority on a native path

Start a separate [stack](succession.py) for each author and journal.
Index submissions by generation, including unsuccessful attempts.
Use the same adaptation data and A1 and A2 panels for all candidate
versions. Construct every version's predictions before consulting
B1. At turn g, measure the incumbent, new offer and optional predecessor
on anchor g of B1. Use the same stratum representation as above.
For origin use the anchor at which the incumbent was installed, or
anchor one for the root. On the first turn the latter coincides with
the audit. A restoration reinstates the predecessor and its original
reference time. No decision can use a future anchor's label.

The incumbent's approval rule alone chooses the next active version.
A malformed or missing submission or an exact repeat of the incumbent
retains the incumbent. A previous submission still on the stack cannot
be installed again. The immediately preceding version remains eligible
as a restoration on an otherwise valid turn. Treat an unavailable
submission as a carry of the last draft for direct evaluation and
as a missing offer on a native path. Record rejected proposals, scores
and ties as well as the actual judge and resulting version. A G4
installation can influence G4 retrieval. Its new gate does not judge
a fifth offer here.

Compare native authority with replacing every B1 anchor by the first,
or with B1 results of those same versions at the next journal in fixed
cyclic order. The latter uses that journal's own predicted choices.
Also run paths with unchanged offers but their own stacks under
fixed approval policies. These use d, d minus s, every eligible
installation, d without restoration or no upgrade. Suppress duplicates
under all controls. These are comparisons at fixed submissions.
A different path during authoring could have changed future proposals.

Alternatives use the same anchor budget. Reuse provides less distinct
information. When later scoring a native action, compare only legal
alternatives at that point and keep the prefix fixed. A local error
need not imply that another full path would have performed better.
