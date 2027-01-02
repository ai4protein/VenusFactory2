# Which decisions account for a change in loss?

We will use the published monthly totals to examine changes between
**every** adjacent pair of generations. This diagnostic complements
the [primary tests](../revision-alerts/HYPOTHESES.md) and the
[early and late contrasts](../revision-transfer/PACE.md). It does
not change the sample, thresholds, writing schedule or release rule.
The analysis is specified during metadata collection, before the
development and evaluation outcomes are opened.

## Count each decision once

The [scorer](../assessment-changes/terminal_cost.py) compares three
actions on a common menu. A reviewer can retain the incumbent, install
the proposed revision or return to a previous draft when one is
available. A change of at least 0.001 in squared error counts as
material. This is a retrospective comparison with the observed outcome.
The reviewer cannot see that outcome when choosing.

A reviewer who retains the incumbent can miss two better alternatives
at once. Let I and B be the numbers of missed installations and missed
returns and W the number of mistaken decisions to retain the incumbent.
The number of decisions missing both alternatives is I + B − W. The
exclusive counts are W − B for installation alone and W − I for return
alone. We will show the three counts separately. The number of unique
errors combines W with harmful installations and harmful returns.
All rates use the full set of decisions as their denominator.

## Account for loss

Measure regret against the best available action for each paper after
the event is known. This minimum is a reference for accounting. It is
unavailable as a forecasting policy. Separate regret into four terms.

1. On a mistaken decision to retain, count the loss above the better
   alternative once, even if both alternatives would have helped.
2. For a harmful installation, count the excess loss over retaining.
3. For a harmful return, count the excess loss over retaining.
4. Keep all remaining regret. It can include differences below the
   threshold or the gains from an even better unchosen alternative.

The fourth term is nonnegative. The four terms sum to the loss of the
chosen action minus the minimum loss. All reviewers receive the same
options on each target. Their minimum loss cancels upon subtraction.
The change in the four terms therefore accounts exactly for the change
in decision loss. This identity does not explain what a writer intended.

## Check sensitivity to a writing block or month

For both fields, calculate each adjacent gain as the earlier decision
loss minus the later loss. Report the matched gain and subtract each
of the three control gains in turn. For each comparison, remove one
of nine writing blocks at a time, then one nonempty calendar month
at a time. Keep the same targets across arms and renormalize by the
remaining number of decisions. Report the extremes and the number
of negative, zero and positive estimates under each deletion scheme.
A sign change indicates sensitivity to the excluded group. These
ranges do not quantify sampling uncertainty. The original intervals
and the criteria for each research question still apply.

The [independent calculator](choice_costs.py) verifies the digest of
`statistics.lock`, follows it to `outcomes.lock` and checks both monthly
tables. It reads neither the paper archive nor individual model replies.
For a completed study, pass the directory and the independently recorded
SHA-256 of `statistics.lock` to the command below.

```sh
python -B -I docs/rsi/revision-external/choice_costs.py "$STUDY" "$SHA256"
```

In the JSON output, `levels` contains counts and total costs in millionths
of squared probability. Divide costs by one million and by `decisions`
to obtain means. In `steps`, gains and component contributions are
already expressed as means in squared probability units. Positive values
indicate lower loss or a larger gain than the named control.

## Verification

The [tests](../../../tests/rsi/test_review_external_costs.py) include
ties, unavailable returns, a difference of exactly 0.001, and a smaller
difference of 0.000999. The artificial probability grid covers 4,698
combinations of menus, binary outcomes and choices. Both alternatives
would have helped on 388 of these combinations in which the incumbent
was retained. Grid frequencies describe test coverage only.
