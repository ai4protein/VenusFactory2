# Analysis conventions before development results

The previous programs act on twelve forecast contexts per paper
(two endpoints by two starts by three parents). A label is repeated
over the six forecasts for the same endpoint. Compute mean audit
gain per paper before the standard error and win fraction. Rank with
six-decimal features, using the same expression limits and tie order
as the [offline judge](../../../src/agent/scientist/evidence_lab/program_judge.py).
A whole-program regret is the chosen loss minus the lowest of the
three losses. Count harm relative to keeping for switches. Count a
missed benefit for keeping. Use unrounded losses for eligibility,
with a 0.0001 minimum as defined in the [design](design.md).
Retain ties including journals where all programs are equivalent.

The ridge comparison fits both switch gains jointly. Its covariates
are an intercept, ten times a switch's audit gain and standard error,
its win fraction, four times its RMS and signed shift, ten times
the other switch's audit gain, and a restoration indicator. Divide
one journal's weight equally among menus and the two switches. The
penalties on the sum of squared errors are 0.5 for the intercept and
2 for each other coefficient. Use the earlier independent linear
solvers, and round predicted gains to millionths before choosing.
Always score keeping at zero. Select the best constant action by
pooled loss with ties in keep, install, restore order. Fit both
comparators on the other three waves when describing development,
and all four waves before evaluating the test groups. Report all
development controls, with no selection to qualify an experiment.
The external mixture uses the original W, J, H probabilities
averaged with equal weights before computing squared errors.

For the four successive differences and the two G4 minus G1 changes
relative to authoring controls, the resampling seed is 72191.
Resample intact journal rows with replacement within each test
group. Use percentile interpolation at (20000-1) times 0.05/6.
Require gains over constant actions, audit, shrunk audit, ridge and
development-selected constant as specified. The mixture is outside
the menu and does not count as a competing decision rule.

If the independent comparison is allowed, compute every decision
from the locked rules, which have no interface to target labels.
Only then evaluate utility. The full data collection necessarily
observes flags when forming the projection. Sealed means excluded
from authoring and scoring before lock, not encrypted or inaccessible
to a repository administrator. No claim of external registration.
