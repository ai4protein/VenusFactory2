# What changed in each proposal

A distinct string need not specify a new way to order titles. Before examining any revisions we specify a descriptive comparison of the [submitted functions](CONTROL.md). It uses only the public writer record. No test, feedback, decision or endpoint in the [prospective analysis](ANALYSIS.md) depends on this comparison.

The reference for each submission is the last valid proposal in the same writing history, initially G0. G1 is counted once per block. Each later submission is counted once in its assigned arm. Failed deliveries and invalid expressions consume opportunities and do not replace the reference. These are proposals, including ones ultimately rejected. They differ from the programs in control at a particular journal.

## Comparison

Use the [integer polynomials](../../../src/agent/scientist/evidence_lab/audit_policy.py) after parsing, sorting factors and sorting terms. In rank, probe and select ignore any common intercept and divide nonzero coefficients by their positive greatest common divisor. For the pair of install and restore scores retain intercepts and divide all coefficients by a single positive greatest common divisor. A change in either score relative to keeping at zero can matter. For the delayed update retain all coefficients because clipping and rounding act on their absolute scale. Preserve signs throughout. A polynomial without nonzero terms has empty support.

Classify the five components separately, in the following order.

1. **unchanged** means the parsed coefficients and terms agree.
2. **same_order** means the coefficients agree after the stated normalization. This proves identical ordering for that component with the same inputs, including ties.
3. **reweighted** means the nonzero terms agree but their normalized coefficients differ.
4. **new_term** means at least one term has never appeared in that field in this history, including G0.
5. **rearranged** means the support changed using only previously seen terms.

Count terms by field. A term moved from installation to restoration is new for restoration if previously absent there. Report previously unused inputs, squares and interactions of different variables separately. A return to an earlier normalized component after an intervening change can occur through a new weighting or a change in support. The count of returns overlaps those categories. A return in the proposal history need not entail a rollback in use.

Different normalized polynomials may induce identical decisions on all sampled questions. Even an identical ordering in one component does not imply identical programs or prompts. A changed submission can affect later writing and the test for duplicate offers. Measure actual decision changes using the [component analysis](MECHANISMS.md). Interpret changes in example selection only when another writing turn is scheduled and its history contains feedback.

## Reproduction

After [writer verification](DELIVERY.md), run `python -B -S revision_forms.py --check HASH` with the SHA-256 of `writer_archive.lock`. The command checks the 156 response entries against 36 proposal histories and rederives `program_forms.json`. The original recording used `--write` with the same digest, which requires an absent target. The [unit tests](test_revision_forms.py) use artificial programs.
