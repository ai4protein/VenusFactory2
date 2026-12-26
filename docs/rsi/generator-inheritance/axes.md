# Separating the seed from the direction of search

These diagnostics were specified before measuring performance on the 2024 review pairs. The [12 planned comparisons](PROTOCOL.md) are unchanged. All additional comparisons are descriptive.

Let S denote the test loss of the seed and D the test loss after selecting from the five candidates on a different group. The measured gain A equals S − D. Its change from G1 to G5 equals (S5 − S1) + (D1 − D5). With the shared G1 proposal, the difference in gain changes between active and a model control k is (S5,active − S5,k) + (D5,k − D5,active). Consequently, a worse seed can inflate the apparent benefit of calibration. A reduction in the harm of calibration can also leave A negative. Report seed loss and the absolute gain alongside every change in A.

Replace each seed with the common G0 rule while keeping the direction of search. Use the same calibration and test groups and both directions. Preserve the five multipliers, clipping and tie resolution. Compare with these alternatives.

* Keep only G0 until the first generator is admitted. From that point on, always use its direction. This condition matches first access to a five-candidate search without any later changes to the direction.
* Take the axis of the original first proposal, even after rejection. Also evaluate that original proposal with its own seed. If it failed, retain G0 and count the failure.
* Vary only the gate with step size 1,000 basis points, or only the carry percentage with step size ten. Keep these two fixed directions separate.

Call the losses under G0, the frozen first admitted axis and the current inherited axis Z, F and H. The common-seed search gain Z − H equals the gain from acquiring the first search (Z − F) plus the incremental gain from subsequently changing direction (F − H). This comparison does not give an alternative development trajectory. Removing a change in direction could have altered later decisions and prompts.

Count how often cost reassignment on an otherwise identical historical path changes the cells supplied to the model. Separately count paired prompts that differ across active and frozen trajectories. Sampling can cause the trajectories to diverge even with identical prompts. An arm difference therefore requires interpretation alongside the actual exposure.

## Complete nomination history

For all five generations, compare the recalibrated parent, the challenger seed, the challenger after common calibration, the retained generator after common calibration and the actual historical proposal rule. Evaluate all changes regardless of admission or withdrawal. Failed nominations use the recalibrated parent in place of the absent generator and the historical incumbent in place of the absent historical proposal. Keep these flags visible. G1 has one physical offer per chain across the three model histories. Conditional comparisons by observed action are descriptive and use outcomes unavailable at decision time.
