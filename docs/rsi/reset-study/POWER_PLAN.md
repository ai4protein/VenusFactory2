# Stress test of the proposed reset comparison

This is a prospective **scenario calculation** using the [historical precision exercise](PLANNING_RESULTS.md). No feedback or assessment outcomes in the 1990–2007 sampling frame can enter the calculation. A favorable scenario cannot certify the design. An unfavorable scenario can identify a scale of effect for which even a partial test would lack sensitivity.

## Target and decision rule

Consider G1, G3 and G5. Within each of two panels measure the aligned procedure's early and late changes and subtract the corresponding restart changes. Do this for both U (absolute benefit against the common starting rule) and D (additional benefit of the correct pairing of terminal feedback), as defined in [the reset design](IDENTIFICATION.md). There are eight contrasts. Use a one-sided 5% family error target over all eight. A simulated success requires positive lower limits for all eight. Also report the frequency for the two late D contrasts alone under the same critical value.

The effect in each two-generation segment is set to a common number of Brier basis points for U and D. Gains against shuffled feedback and the absolute gains can differ in an experiment. The simulation sets both improvements to the same size to compare designs on a single scale. It assumes zero drift for the restart arm. It omits additional tests for absolute improvement within the aligned arm, the no-feedback control, sham history, independent redraws and downstream propagation. Its probability of joint success is thus an optimistic diagnostic for that set of additional requirements under the stated model and critical value.

## Sampling model

Use the bootstrap standard deviations of conditional U and D on the two old development panels as proxies for aggregate panel noise. They describe one simple control and are not estimates of a future model's variability. Assume the two types of noise have correlation 0.5. Each panel has its own aggregate disturbance for a submitted generation and arm. The disturbance is shared by all learning paths facing the same external cases. Halve its variance when all feedback groups, scoring groups and proposal sources double. Hold it fixed if only learning paths increase. Use independent panel disturbances.

Add learning-path disturbances common to the two panels. The standard deviation on each outcome for one path is fixed by scenario. All disturbances are zero-mean Gaussian with first-order autoregression across successive generations, independent across arms after conditioning on a shared innovation component. At each generation the aligned and restart innovations have correlation 0.5. Draw distinct paths independently. Before G1 both arms have zero gains. Generate G1 once per path and share its entire state. For each later generation deliver a fresh procedure unless the submission fails. A failed aligned submission retains the last delivered state and a failed restart submission retains its original G1 state. Failures carry the associated noise and effect. Use independent failures across paths and arms after G1. The aligned successful proposal's effect at generation g is (g−1)/2 times the specified two-generation gain. Restart proposals have no effect. No arm can select among repeated samples.

| Scenario | Learning paths | Independent case multiplier | Single path SD | Generation correlation | Failure probability |
|---|---:|---:|---:|---:|---:|
| Reference | 12 | 1 | 0.10 | 0.5 | 0.04 |
| More paths | 48 | 1 | 0.10 | 0.5 | 0.04 |
| More cases | 12 | 2 | 0.10 | 0.5 | 0.04 |
| Both doubled case sets and more paths | 48 | 2 | 0.10 | 0.5 | 0.04 |
| Favorable persistence | 12 | 1 | 0.05 | 0.9 | 0.04 |
| Volatile updates | 12 | 1 | 0.20 | 0.0 | 0.10 |

One unit of cases means twelve feedback groups, seventeen scoring groups and four sources in each role per panel. Each group uses six journals. Across panels, independent sources and entirely new journals are required. With development held at 360 journals, doubling evaluation cases requires 1,056 journals. Neither number guarantees the availability of the proposed offers. The failure probabilities, covariance and path scales are planning assumptions. Earlier deliveries had 9 timeouts among 256 calls. The simulated rates describe sensitivity, not a new provider measurement.

## Computation

Use 12,000 calibration trials to estimate null standard deviations and the 95th percentile of the maximum standardized null contrast. Use a different 20,000 trials to estimate the chance of any false positive, with a 95% Wilson interval, and joint detection at gains of 0.05, 0.10, 0.20 and 0.40. Reuse the same disturbance and delivery draws at all gains. Compute the smallest common gain giving at least 80% joint detection in those simulations by sorting the trial-specific break-even effects. A zero-slope contrast below its threshold makes that trial unattainable. Use PCG64 seeded by SHA-256 of the literal `reset-power-v1`, scenario key and calibration or validation role joined by vertical bars. The scenarios are fixed in table order. Do not choose a favorable scenario after the calculation.

As a planning check, compare the reference probability with 80% at the predeclared 0.10 scale. A smaller probability means the minimum-sized design does not justify a confirmatory campaign under these assumptions. Do not repurpose any of the held-out samples, assert equivalence, change the effect threshold or use simulated outcomes as evidence for the agent.
