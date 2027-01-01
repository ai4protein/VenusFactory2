# Opportunities to learn from a decision

The [entry criteria](DESIGN.md) were met. This decision used only the 280 manuscripts completed by the cutoff. The time split, computational methods and tests were recorded in commit `2f0e48123f32952d28ecd6f22c4c577ff49b24f4` before any tabulation of changed assessments. Reading the same 280 pairs a second time and repeating the calculations reproduced [the result](admission.json) with SHA-256 `433be6a77dca8bb570a71ea455305ed81fefc2313e7697b7418b86e9c176f478`. No writing requests or observations of subsequent changes were required.

| Role | Change | No change | Total |
| --- | ---: | ---: | ---: |
| Fit | 23 | 59 | 82 |
| Earlier library | 15 | 23 | 38 |
| Wave 1 | 15 | 25 | 40 |
| Wave 2 | 20 | 21 | 41 |
| Wave 3 | 15 | 25 | 40 |
| Wave 4 | 14 | 25 | 39 |

## What could have happened

Every teaching manuscript had an offer at the final choice. Only 89 had an earlier version to return to. The two alternatives are compared with keeping on exactly the same manuscript. A benefit or loss requires an absolute difference of at least 0.001 in Brier loss. Smaller changes contribute to the continuous scores. They do not enter the directional counts.

| Wave | Offer | Better | Worse | Return available | Better | Worse |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 40 | 23 | 17 | 19 | 9 | 10 |
| 2 | 41 | 17 | 24 | 27 | 6 | 21 |
| 3 | 40 | 22 | 18 | 22 | 9 | 13 |
| 4 | 39 | 25 | 14 | 21 | 10 | 11 |
| All | 160 | 87 | 73 | 89 | 34 | 55 |

Each direction was observed on at least 12 manuscripts and in all four waves. These measures describe the available choices. They do not establish what a trained reviewer can learn.

## What the prefix-loss reviewer chose

| Wave | Kept | Missed a gain | Installed | Harmful installs | Returned | Harmful returns |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 30 | 20 | 8 | 4 | 2 | 1 |
| 2 | 31 | 16 | 6 | 4 | 4 | 3 |
| 3 | 31 | 19 | 8 | 2 | 1 | 0 |
| 4 | 30 | 22 | 5 | 4 | 4 | 1 |
| All | 122 | 77 | 27 | 14 | 11 | 5 |

Of 122 choices to keep, 67 passed up a better proposal and 22 a better predecessor. In 12 of those cases both changes would have helped. This gives 77 missed gains, counting each manuscript once. The same 38 earlier cases supplied all 640 observations, with 29 appearances for the most frequently used one. This dependence limits the information available to a writer. Counting the four observations again as separate outcome tests would also give a misleading impression of sample size.

The specificity of the historical exercise matters. A realized improvement on one article does not imply that a probability was better calibrated. In particular, five harmful returns among eleven returns are too few to support a general claim about reversals. Decisions in the later cohort have yet to be assessed at this stage.
