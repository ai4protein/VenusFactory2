# Editing a good rule can erase the apparent benefit of learning

Using the real outcomes of a screening decision improved the average return of an elementary fitting procedure over rotated feedback in all four development years. It exceeded the best of the five prespecified fixed rules in 2025 alone, by 0.000347 percentage points. The [prespecified development check](PROTOCOL.md) failed.

## A comparison on the next set of reviews

A two-parameter method chooses how to combine the historical advantage of a title ranker with its performance in the current review, and how readily to start a trial when those observations disagree. One historical block determines the parameters. A different block measures their value. Each assessment year contains 60 groups of six review queries, each with eight comparisons. These are 2,880 comparisons per year with shared papers and rankers. The same comparisons are replayed under each starting rule.

Values are mean gains in top-ten citation credit in percentage points per scored pool. Higher values favor the proposed ranking change. The two fitted methods and the rotated comparison average over five starting rules. The equal-weight rule is one of the five. The last column chooses the best point in the grid after observing each evaluation block and gives the highest score in the family on that block. An earlier selection can attain this score by chance.

| Year | Five starts | One parameter | Both parameters | Rotated | Fixed equal weights | Block ceiling |
|---|---:|---:|---:|---:|---:|---:|
| 2022 | 1.391840 | 1.469444 | 1.519965 | 1.462326 | 1.545139 | 1.589410 |
| 2023 | 1.426910 | 1.515799 | 1.524306 | 1.505208 | 1.583333 | 1.633681 |
| 2024 | 1.506250 | 1.698958 | 1.717882 | 1.642708 | 1.752604 | 1.791667 |
| 2025 | 1.378646 | 1.573958 | 1.612326 | 1.525868 | 1.611979 | 1.649306 |

The two-parameter method maximizes the same objective for all targets. Only ties allow the previous parameter values to affect the chosen maximizer. It selected the same replacement for all five targets in 15 of the 20 blocks. A replacement can improve weak targets while damaging an effective one. With rotation, the reassignment itself depends on the starting actions, so the comparison also depends on the target.

## What happened to each starting rule

| Starting rule | Original | With both parameters fitted | With rotation | Actions changed | Higher return | Lower return | Additional hits | Hits lost |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Historical ranking | 1.196832 | 1.595486 | 1.456814 | 2,206 | 1,064 | 625 | 2,874 | 1,037 |
| Current review | 1.491319 | 1.592231 | 1.518229 | 2,099 | 822 | 656 | 1,538 | 1,073 |
| Both equally | 1.623264 | 1.593967 | 1.614800 | 672 | 210 | 251 | 346 | 481 |
| Liberal entry | 1.514757 | 1.592448 | 1.608941 | 1,552 | 612 | 388 | 1,073 | 715 |
| Conservative entry | 1.303385 | 1.593967 | 1.471354 | 2,417 | 1,050 | 725 | 2,433 | 1,094 |

Each row covers the same 11,520 decisions. The change and hit columns compare the two-parameter method with the original. Opposing shifts can cancel on a given decision. Starting from equal weights, the method made 211 changes without altering the total return, gained 346 hits and lost 481. It improved on its starting rule in 7 of 20 blocks. With equal weights as the starting point, full fitting scored below the rotated control in each year, by 18, 29, 44 and 5 hits respectively. Even the best single grid point chosen retrospectively within each year scored only 1.554688, 1.584201, 1.769965 and 1.624132, respectively.

Here the sign of the terminal outcome alone defines each error. On the equal-weight starting rule, false refusals changed from 1,025 of 5,725 to 1,033 of 5,706. Withdrawals of ultimately beneficial alternatives changed from 124 of 414 to 137 of 494. The count rose while the proportion fell from 29.95% to 27.73%. Harmful acceptances decreased from 862 of 5,381 to 852 of 5,320. These denominators include terminal ties. The value of a trial may differ from the terminal advantage, so the return calculation includes both periods.

## Interpretation and verification

The evidence is consistent with a benefit of fitting the common ranking tradeoff when starting from poor rules. It does not show that an editor learned which targets to change. The five starting points, the 189 grid points and the block-specific ceiling are controls for future experiments. A stronger editor must demonstrate its value on the same well-performing targets with the same evidence and preserve useful existing decisions. These historical comparisons will remain development material.

Run from the repository root with Python and NumPy.

~~~sh
python -B docs/rsi/editor-support/test_support.py
python -B docs/rsi/editor-support/verify.py
~~~

The [verifier](verify.py) reproduces [all recorded choices](results.json) and compares 500 profiles with a separate [standard-library implementation](independent.py). The independent calculation uses all 288,000 action positions across repeated comparisons. This count does not measure sample size. The first synthetic test run exposed an incorrectly shaped grid axis in the vectorized implementation. It stopped before the diagnostic used the review data. After correcting that axis all five synthetic tests and the historical comparison passed. Neither script calls a model. No new documents enter this diagnostic. A [separate availability audit](availability/README.md) assesses whether a new citation source could supply independent questions.
