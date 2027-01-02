# Admission for a comparison of revision strategies

Apply the [allocation requirements](PRIOR.md) first. All thresholds below
concern the fitting and teaching papers only. Keep ordinary application
settings unchanged.

## Observed event

On a specified bioRxiv subject feed, let Y be one if a record for version
two with the same work key appears within 180 days inclusive of the date
of version one. Otherwise Y is zero. An absence from this feed is not
evidence of absence from other services. Never use a positive outcome
early. An observation with first date t becomes usable only after t + 180
days, whatever its value.

Separate the records mechanically by role. The development reader receives
only first-version metadata and version dates of the fitting cases,
teaching library and teaching waves. The final input reader may open the
matched support observations and the target's first-version covariates only
after the writing histories close. A separate file holds target version
dates. Do not compute target outcomes until all forecasts and decisions
have been fixed and replayed.

## Reference forecasts

Use the basic and rich penalised logistic fits from the [coverage
study](../evidence-availability/access_forecast.py) and check the solutions
with [decimal arithmetic](../evidence-availability/verify_forecasts.py).
Minimise the total negative log likelihood plus twice the sum of squared
non-intercept coefficients. The basic fit uses e and f. The rich fit
uses all eight inputs. Round to integer thousandths, halfway away from
zero, and clip each feature to [−1, 1]. Compute products after rounding.

| Name | Feature |
| --- | --- |
| e | Indicator that the title mentions protein or proteins |
| f | (abstract word count − 175) / 175 |
| g | (title word count − 15) / 15 |
| h, i | f squared, g squared |
| j, k, l | e f, e g, f g |

For S events in N fitting records, the pooled probability is
P = (S + 1)/(N + 2). Within a matching stratum use B = (s + 4P)/(n + 4)
with the stratum counts. Fast and slow updates use (r + kB)/(m + k)
after observing r events in m completed cases, for k = 2 and 16
respectively. Use the rounded B for this last formula. Round all
probabilities to thousandths and bound them to [0.01, 0.99]. The initial
fit and coefficients never change across experimental arms or subjects.

## Common decisions

Each manuscript presents four completed observations in chronological
order, followed by a target. Start with the basic logistic forecast.
Offer in order the rich fit, stratum rate, fast update and slow update,
rotated to the left by the zero-based target index modulo four. Restart
the index in each teaching wave and in each evaluation field, following
the [assigned order](PRIOR.md). Use the same options for all reviewers.

At each choice, compare keeping, installing or returning to the last
version below the incumbent, if one exists. The common history selects
the lowest cumulative squared error, breaking ties in that order. Score
each earlier forecast as it would have stood before that outcome was
revealed. The first choice follows the first observation. A reviewer's
advice can affect its own error memory, while the common history fixes the
options at each step. Count each target once, at the fourth choice.

## Admission criteria

Use all the teaching targets and retain all exclusions. Count an available
alternative as beneficial or harmful when its Brier loss differs from
keeping by at least 0.001 in that direction. Count harmful accepted
installs and returns separately. A missed opportunity here requires
keeping when an offered alternative would help. Count the union of
missed opportunities as an additional check.

- Each outcome must occur at least 16 times in fitting and six times
  in each of the four waves.
- Each of the four kinds of opportunity (beneficial or harmful install,
  beneficial or harmful return) must occur on at least 12 distinct
  targets and in at least three waves.
- The common historical selector must produce at least one harmful
  install, one harmful return and one missed opportunity in the waves.
- Two numerical implementations must agree on the fits, probabilities,
  menus, choices, opportunities and errors.

A failed requirement stops writing and scoring on this frame. Do not
alter the teaching waves or the menu order. These requirements test
whether decisions and errors are observable. They do not establish power
to resolve a useful effect on future manuscripts.
