# Correct attribution changed decisions but did not consistently improve them

A supervisor can learn from a rejected upgrade only if its later performance is observable. We varied which completed offers supplied this feedback in the [development replay](CREDIT.md). The same four early paths supplied all three proposal sources in generation one. Seven of the 52 original deliveries failed. The counterfactual calculations generated no additional proposals or independent observations.

## Entry and withdrawal respond to different information

Each cell below describes 16 scheduled opportunities in generations two to five. An opportunity is counted if at least one assignment changes its decision or payoff relative to correctly linked feedback. The last two columns are differences in Brier basis points per scheduled opportunity. A positive difference favours correctly linked feedback. Mean absolute movement measures how much the intervention can change realized returns, regardless of direction.

| Proposal source | Reassigned feedback | Assignments | Entry | Continue if tried | Action | Payoff | Linked minus mean | Mean absolute movement |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Inherited | Trial and audit | 20,736 | 4 | 1 | 4 | 3 | +0.000712 | 0.001368 |
| Inherited | Entry value alone | 20,736 | 4 | 0 | 4 | 3 | +0.000329 | 0.000985 |
| Inherited | Audit alone | 20,736 | 0 | 1 | 1 | 1 | +0.000382 | 0.000382 |
| Reassigned prompts | Trial and audit | 82,944 | 5 | 1 | 5 | 4 | +0.000090 | 0.000872 |
| Reassigned prompts | Entry value alone | 82,944 | 5 | 0 | 5 | 4 | +0.000129 | 0.000598 |
| Reassigned prompts | Audit alone | 82,944 | 0 | 4 | 4 | 3 | −0.003579 | 0.004032 |
| Restart | Trial and audit | 331,776 | 2 | 0 | 2 | 2 | −0.001377 | 0.001377 |
| Restart | Entry value alone | 331,776 | 2 | 0 | 2 | 2 | −0.001377 | 0.001377 |
| Restart | Audit alone | 331,776 | 0 | 0 | 0 | 0 | 0 | 0 |

Transferring trial and audit outcomes together preserves their pairing and changes their relation to the initial evidence. Transferring the audit alone preserves the first trial at its original position and breaks its relation to the audit. These answer different questions. In all three sources the audit-only intervention produced the same distribution of choices as the additional control that fixes all entry histories. The absence of a response on restart proposals leaves the effect of audit attribution unidentified on those offers.

## What happened at generation three?

On inherited offers, the linked advantage over transferring both outcomes was zero, −0.000892, +0.004159 and −0.000420 in generations two through five respectively. At generation three the entry-only perturbation reproduced the negative difference. Changing audit attribution alone had no effect there. This localizes sensitivity on those fixed offers. It cannot explain how the model generated the original proposals or establish a general cause of third-generation deterioration.

Across all four later generations, omitting the contribution of path zero changed the inherited advantage over joint reassignment from +0.000712 to −0.000297. For every positive overall contrast, at least one omission erased or reversed the advantage. Learning histories stayed fixed during omission. No trend in the ability to improve follows from these comparisons.

## Verification

[Full results](credit.json) retain every distinct trajectory with its multiplicity. The [primary calculation](credit.py) uses exact fractions and the previous decision learner. An [independent implementation](check_credit.py) reconstructs choices and multiplicities on a common integer scale from the public ledger. Both reproduce the original linked decisions. The [synthetic mediation test](test_credit.py) initially used a terminal loss of 9. It changed continuation but left enough prior gain for admission to stay positive. Increasing the synthetic loss to 19 crosses that boundary. No recorded payoff changed.

```sh
python -B -S credit.py
python -B -S check_credit.py credit.json
python -B -S -m unittest test_credit
```
