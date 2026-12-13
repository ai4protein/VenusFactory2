# Can a period-finding agent get better at improving itself?

## Locked analysis plan, LINEAR RQ3 version 1

Freeze this plan and the data split before computing scores. Record the code revision and a digest of predictions before reading evaluation periods. Keep unsuccessful runs in separate directories. A public archival task provides a reproducible retrospective test. It does not make the observations secret or certify prospective discovery.

**Claim under test.** A later update rule obtains a larger one-step improvement on unseen stars than an earlier one when both start with the same period solver, evidence and trial allowance. Improvements of the accumulated solver alone do not establish this claim. This experiment concerns a bounded algorithmic astronomy agent and a single survey. It does not test a general language model or alter a production agent.

### Observations and split

Use the [astroML LINEAR light curves and catalogue](https://www.astroml.org/_modules/astroML/datasets/LINEAR_sample.html) at astroML/astroML-data revision `869ca28294159d4c6302c1e63b9402bd54abf29f`. The scientific task is to recover the catalogue period from time, magnitude and uncertainty alone. The catalogue and light curves are related measurements. Agreement is not independent confirmation of the physical period. See [Palaversa et al. (2013)](https://doi.org/10.1088/0004-6256/146/4/101).

| File | SHA-256 |
| --- | --- |
| allLINEARfinal_dat.tar.gz | 732c7d861c9b24f11b679f744e80f92940c2e654e9307b0a09ba55a7d7823304 |
| LINEARattributesFinalApr2013.dat.gz | a4f71e2b3f7d3a86f5ecc60852c95e8f783e2e58a57a40b4e9ad6474d4612f47 |

The initial feasibility check found 7,010 curve IDs, 6,146 catalogue IDs and 5,204 common IDs. Remove both members of any common-ID pair within 30 arcseconds before allocating tasks. Sort by the hexadecimal SHA-256 digest of UTF-8 `linear-rq3-v1/` followed by the decimal integer ID, breaking ties by ID. Use the first 5,120. List all unmatched, near-neighbour and unused IDs with reasons. Do not replace failed assignments.

Use 40 disjoint lineages of 128 stars in that order. The first 72 stars in each lineage are three chronological experiment rounds of 12 historical calibration stars and 12 separate historical selection stars. Here chronology is experiment order, not the order of the astronomical observations. The next 16 are a fresh adaptation block. The last 40 are the untouched evaluation block. Calibration, selection, adaptation and evaluation never share an object. Keep sky coordinates, catalogue class, photometric attributes and catalogue periods out of the solver. Evaluation periods are withheld from all update and candidate selection steps. Reuse one evaluation block per lineage to pair the four generations. Score all generations only after all predictions are sealed.

### Agent and controls

The fixed observation stage proposes spectral peaks and sidereal aliases, refines periods using the observation times, and estimates phase dispersion, odd/even-cycle differences and brightness asymmetry. The founder solver S0 takes the strongest peak. A small vocabulary of astronomy-specific edits changes the interpretation of harmonics and aliases. Each update rule has three ordered investigation slots. On a labelled calibration block the rule inspects the current solver and the three alternatives. Only a strict increase in the number of correctly recovered periods can replace the incumbent. Break ties by slot order with the incumbent first.

For three generations the parent diagnoses its remaining period errors on its historical calibration block. It proposes two replacements for the least useful investigation slot, prioritizing edits associated with the observed alias or harmonic failures. Compare the parent and both candidate update rules on the same calibration block and then score their selected solvers on that round's historical selection block. Change the update rule only on a strict selection gain over the parent. Carry the winning rule and its chosen solver forward. Retain rejected candidates, unchanged generations, task-level misses and failure codes. A separate frozen lineage uses the founder rule throughout and performs the same shadow comparisons without adopting proposed rule changes. Historical selection observations may influence subsequent generations, never the evaluation block.

For G0 through G3 evaluate each rule on a fresh copy of S0. Use precisely the same adaptation block and three edit slots. Score these paired controls on exactly the same evaluation objects.

- **Updated** uses correctly matched adaptation periods. **Frozen** applies the original rule with the same feedback and budget.
- **Permuted** averages 15 separate trials, one for each nonzero cyclic shift of the 16 adaptation periods. Each trial has the same budget. They are negative controls and never compete for selection.
- **Uniform** averages the three edit choices without feedback, to detect improvement caused by better default alternatives alone. **Base** makes no edits.
- **Parent** and **fixed parent** record the two accumulated solvers without fresh adaptation. They measure ordinary task progress separately.

The observation stage is shared across arms. Account for all logical proposal slots and evaluations even on duplicate alternatives. Report execution time and any technical interruptions separately. This controls the number of attempts, not actual CPU time.

### Outcomes and decision

The primary outcome is the fraction of all assigned evaluation stars with absolute relative period error at most 0.001, using `10**logP` days as the catalogue reference. An exact harmonic is not a primary success. Separately report recovery allowing half or twice the reference at the same tolerance. Missing predictions, invalid values, insufficient observations or numerical failures count as misses. A data integrity error invalidates the run. Never use a surviving subset as the denominator.

For each lineage compute four-generation trajectories of A = updated minus frozen, C = updated minus permuted, and D = updated minus uniform. A equals the difference in one-step improvement because the starting solver is identical. Report all arms and the raw gain over S0. For each of A, C and D report the three adjacent increments, G3 minus G0 and the ordinary least-squares slope over generations 0 to 3. These 15 predeclared contrasts form one family. Use 50,000 paired resamples of 40 whole lineages with replacement, NumPy default RNG seed 20261213, linear percentile intervals with Bonferroni-adjusted two-sided family coverage of nominal 95%. No resampling of repeated star-by-version rows as independent data. Uncertainty is conditional on this survey and the locked procedure.

Only call the pattern sustained when **all nine adjacent increments** have positive lower bounds and nonzero variation between lineages. A favourable last generation alone is insufficient. Report unresolved, null or adverse findings. Correct implementation, independently checked arithmetic, preserved failures and reproducibility determine code acceptance irrespective of effect direction. No switching endpoints, adding generations, or retuning on evaluation periods after opening the scores.
