# Checking the decision totals

Supplement to [the pilot](PILOT.md), written during acquisition before the coverage check or scoring. Re-count all three pairs using signed physical choices. For each orientation let z = +1 mean the earlier locator, z = -1 the later locator. A decision is the most recent nonzero sign through the previous window, falling back to the initial choice. Use the sign of early minus late successes for direct utility and late minus early loss for the proxy. For forced installation, use only the sign at W1, with the installed method as fallback. This calculation has no state transition loop.

Let D be the early locator's number of correct answers minus the late locator's on the two new reports. The direct minus proxy difference in successes in a window is

    (z_direct - z_proxy) * D / 2.

Check all counts of harmful, beneficial and tied actions as well as the distinct journal totals and the point estimates for every period. Verify the oracle by adding the better success count on each window without reference to decisions. Distinguish that bound from using one hindsight choice per journal for three windows and from using the same method for all journals. All three are descriptive references with access to outcomes.

For context, partition direct minus proxy into cases where the preceding window favors the same method, favors opposite methods, or produces a tie in either or both criteria. Report decisions, differences of choice, differences affecting success, sum of signed differences and sum of absolute differences. These are raw totals over **both** orientations, so halve them before comparing to an orientation-averaged number of papers. They do not change the primary comparison, numerical gate or interpretation. A penalty on abstention or giving different value to false selections and omissions would define another task.

## Hand-checkable example

Take two papers per window with all mentions in Results. Window X has one mention at 0.57 in the first paper and two at 0.81 and 0.94 in the second. The 0.65 and 0.75 locators get 2 and 1 correct, respectively, with Brier sums about 0.47943 and 0.43241. In Y reflect the positions by subtracting them from 1.4 and re-sort. The two methods exchange results. For X, Y, X, X, the direct rule minus the proxy yields -50, -50 and +50 per hundred, giving zero in the last two windows combined. The two direct rollback opportunities across both orientations comprise a benefit and a harm but represent one informative journal. A separate symmetry check verifies how tied Brier sums are treated after rounding the two-paper sums to 12 decimal places.
