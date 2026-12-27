# The proposed minimum sample has little sensitivity to a small joint improvement

Under the reference assumptions, none of 20,000 validation trials detected the specified 0.10 basis point improvement in all eight contrasts. The conditional 95% Wilson interval for that frequency extended from zero to 0.0192%. This is a result of simulation. It gives no estimate of Scientist's actual improvement. We do not recommend running the minimum design as a confirmatory study.

## Results of all six planned scenarios

Each row used 12,000 simulations for calibration and a separate 20,000 for validation. The [plan](POWER_PLAN.md) defines the assumed effects, noise and missing submissions. The joint criterion covers early and late changes in two measures on two panels. The late D column uses only the late difference in the benefit of correct pairing on both panels, with the same critical value. The last column reports the simulated effect required **per two generations** for 80% joint detection. All calculations use the scale of reductions in mean Brier loss in units of 0.0001.

| Scenario | Any false positive under the global null | Late D at 0.10 | Joint at 0.10, events out of 20,000 | Effect for 80% joint detection |
|---|---:|---:|---:|---:|
| Reference | 5.025% | 27.31% | 0 | 0.327 |
| More paths | 4.705% | 52.88% | 0 | 0.302 |
| More cases | 4.215% | 37.86% | 2 | 0.249 |
| Both | 4.675% | 79.41% | 15 | 0.219 |
| Favorable persistence | 4.970% | 99.64% | 1,318 | 0.162 |
| Volatile updates | 4.600% | 6.11% | 0 | 0.456 |

In the scenario with four times as many paths and twice as many cases, the late feedback comparison was detected in nearly four fifths of simulations. Only 15 of the same 20,000 trials met the joint criterion. Testing the late contrast alone would answer a narrower question. More paths leave uncertainty from the shared cases largely intact. A study of learning across independent tasks needs precise measurements of the change in absolute return as well as the effect of matching historical consequences to actions.

These simulations stress-test the proposed design. The assumed covariance, effect size, learning path distribution and model delivery rates are uncertain. The scales used here come from simple controls on previous development data. A different decision problem may behave very differently. The global-null calculation does not demonstrate strong error control under arbitrary partial alternatives. Wilson intervals condition on the simulated critical value. They omit uncertainty in its calibration. Some additional requirements for an empirical claim are absent, including propagation, an independent rerun and the gains over withholding all feedback. This calculation cannot determine the true power of an unobserved campaign.

## Numerical review

[Simulation code](power_scenarios.py) allows a failed G1 draw to leave zero gain in both arms. Subsequent disturbances follow the latent autoregressive process even after missing deliveries. A failed update changes the submitted state used in scoring, without a new draw. With all deliveries present and persistence of 0.5, let V be path variance divided by path count plus aggregate panel variance divided by case multiplier. The early and late variances are 15V/16 and 375V/256. Their covariance is −45V/64 because G3 enters the two increments with opposite signs. [Tests](test_power.py) check these identities, shared path covariance across panels, failed submissions and reproduction of the archive.

An initial covariance unit test failed because it applied the assumed correlation of 0.5 to the total standard deviations after combining the two noise sources. The model applies that correlation to each source separately. The corrected expectation sums their covariances and passes at the original tolerance. An independent code review also identified a rounding issue in determining the smallest effect that passes a strict inequality. The revised test checks the original decision inequality and adjacent floating-point values. Relative to the [first output](power.json), the threshold in the more-paths scenario changed by 5.55 × 10⁻¹⁷. Event counts were unchanged. See the [verified output](power_verified.json) for the results at every planned effect size. Run `python -B power_scenarios.py` in this directory to reproduce them.
