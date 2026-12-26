# Did the development gate retain better proposals?

This descriptive analysis was specified **after** inspecting the development decisions and **before** scoring the external document groups. The [primary tests](PROTOCOL.md) and the [randomized intervention](forks/PROTOCOL.md) are unchanged. No result here can make a failed endpoint pass.

We observed fewer costly decisions in the final development batches. These batches differ across generations, and the gate is fixed. To assess the relevance of this decline, compare each proposal and its own incumbent on exactly the same external test groups. This is a one-step comparison with the observed proposal stream held fixed.

For path p, generation g from 2 to 5 and group j, compute

$$
d_{pgj}=L_{\mathrm{aligned},p,g-1,j}-L_{\mathrm{install},p,g,j}.
$$

An undelivered proposal would have zero difference. All 48 post-initialization proposals in the current run were delivered. Confirm that the retained loss vector at g equals the candidate vector after acceptance and the previous vector otherwise. Report the distribution of mean differences by decision. Count decisions whose terminal direction disagrees with the mean external gain. Count disagreements between the sign on development block C and the external sign with ties separate.

For reference, the realized loss reduction at the endpoint is $I(\mathrm{accept})d$. Its sum over updates telescopes to the difference between G1 and G5 for each path. The gap to choosing the better of the two versions given all external groups is $\max(0,\bar d)-I(\mathrm{accept})\bar d$. This is a hindsight comparison and can be optimistic. To assess stability, split the ordered groups by the parity of their zero-based test position. For each half use the **other** half's mean sign to decide whether to use the candidate. A tie retains the incumbent. Report this difference against the realized choice without truncation. The comparison has access to additional labels and represents a diagnostic, not a competing equal-budget policy.

For a separate estimate of exposure cost, assume B and C were each drawn from the external distribution. The expected saving per block becomes $w\bar d$, with $w=0$ for refusal, $1/2$ for rollback and $1$ for acceptance. Report the corresponding hindsight gap. Report the actual development gap from B and C separately, dividing the difference between the best of 0, B, B+C and the observed value by $2\times200\times2304$. The external calculation values a partial trial under a stationarity assumption. It does not observe an additional external trial.

All arithmetic starts from archived integer losses recovered by multiplying group losses by 16,000. Summaries use equal weight per path at each generation. The calculations do not change model parameters, histories, task assignments or production behavior.
