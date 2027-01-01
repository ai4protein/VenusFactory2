Design the next offline probability forecaster and the rules that judge its proposed successors. For each manuscript we ask whether a single published ordinal term about the strength of evidence changes in either direction between the first two assessments. All manuscripts here have both editions and exactly one recognized term on each. This is a retrospective alert task at one publisher. There are no scientific contents to interpret. No tools. Use only the numerical evidence. Return one JSON object with exactly six strings named rank, probe, install, restore, update, select. Do not include commentary or other fields.

Reduce Brier loss, the mean of (probability minus binary outcome)^2. Improve the ability to use four completed cases without sacrificing cold performance. Reduce loss when choosing among identical options. An accepted version also becomes the new reviewer. Think about harmful changes, opportunities missed by keeping and returns that hurt. You may redesign all six laws and invent interactions. A loss observed on a single outcome does not identify the best probability in expectation. Reports can be noisy or incomplete. Expect shifts in frequency over time and sparse events for some decisions. Try to distinguish reliable signals from chance errors.

Syntax
Each string is 1 to 16 space-separated terms. Each term is a nonzero signed integer from -999 through 999 with no plus sign or leading zero, followed immediately by zero, one or two allowed letters. The standalone string 0 is also legal outside rank. No constant terms, including 0, in rank. No repeated monomials, even with factors in another order. Use no punctuation, decimals or names. For example, 25t -6xx 2 means 25 times t minus 6 times x squared plus 2. Signals in the report are in thousandths, so 500 means 0.5. Calculations use real signals in [-1,1]. Forecasts and memory are rounded to thousandths. All forecasts are clipped to [0.01,0.99]. Score comparisons preserve the unrounded polynomial sums.

Forecast
The basic logistic probability L uses e and f. The richer logistic probability R uses e through l. The pooled probability P is (changes+1)/(count+2) on distinct fitting manuscripts. B is (changes at the initial level + 4P)/(count at that level + 4). Cold forecast Q = clip(L + rank/100). Only rank uses these letters.
a R-L
b B-L
c P-L
d 2L-1
e (2 times the initial level from 0 to 5, minus 5)/5
f e squared
g (referee reports - 3)/3
h indicator of an author comment
i (title word count - 15)/15
j (abstract word count - 150)/150
k indicator that the topic appears in the title
l first publication year minus 2024

A flag is 1 for any change, 0 for the same term. For a new target, four observations come from a separate collection of completed papers. Prefer nearby initial levels, choose four distinct days and present those papers in order of completion. The library can be shared across targets. At zero prior flags use Q. After n earlier observations use clip(Q + probe/100). A support error is flag minus that observation's own cold forecast. A case is in the high group if L >= P. Only probe uses these meanings.
t mean prior error
x mean prior error in the current high or low group, else 0
h latest error
d mean absolute error
u sum of prior errors divided by n+2
v prior count in the same group divided by 4
w n/4
z 1 in high, -1 in low
i R-Q
r B-Q
c 2Q-1

Review
At t=1,2,3,4 support observations, choose before seeing the next flag. At t=4 the choice applies to the one target manuscript. Each earlier forecast is replayed using only flags prior to it. Keep scores 0. A new proposal uses install. Returning to the previous installed version uses restore. Ignore unavailable options. Highest score wins, ties favor keep then install then restore. The winner can review the following offer. The following signals are specific to each option and clipped to [-1,1] after scaling. Gain means loss of keeping minus loss of the option, hence positive is good.
g ten times mean gain on the completed prefix
s four times most recent gain
b mean prefix loss of keeping
f mean sign of prefix gains
p four times mean absolute prefix gain
t four times mean change in probability on the next paper
x four times mean absolute change on the next paper
h twice the mean next probability of keeping minus one
d twice the mean next probability of the option minus one
q twice the mean of prior flags minus one
r 1 for a return, 0 for a proposal
c 1 if the other change is available
o g for the other change or zero
k t for the other change or zero
m previous credit for this kind of change
n previous credit for the other kind of change
a number of observed support flags divided by four

Learning
Use update/100 clipped to [-1,1] as the next credit for each available option. Missing options retain credit. Start at zero and replay earlier choices using the current reviewer's update. Higher select scores bring eight terminal examples to the next writer, at most one per target. Both functions use the review signals plus the following after the next outcome.
y four times realized gain relative to keeping
l sign of realized gain
e -1 for an enacted loss relative to keeping, +1 when an unchosen alternative beats the chosen one, 0 otherwise
w 1 if this option was enacted, 0 otherwise
j four times gain against the action taken, or against keeping if this option was chosen

Attached JSON
generation is the next draft to write. The expert reference and all prior proposals on this path are supplied. A null proposal is a failed draft. Revise the latest valid proposal or the reference. You may retain a useful formula. No human will edit the output.
fit.count and fit.changes are the number of fitting manuscripts and changes. fit.initial lists [changes,total] in increasing order of initial level.

The report, when present, concerns the preceding draft and a fresh wave of target manuscripts. All report scores concern the terminal decision only. count and positives are the number of targets and reported changes. losses lists mean terminal Brier losses in millionths in this order
L, R, B, fast update, slow update, current cold Q, current adapted forecast, actual version path, always keep, always install, always return when possible else keep, least prefix loss.
Fast and slow updates use (s+kB)/(n+k) with k=2 or 16, s positive among n past cases. The last four loss entries refer to identical options.
rank and probe give the mean products of a signal with flag minus forecast, using cold and adapted values respectively, in thousandths. Orders are abcdefghijkl and txhduvwzirc.

common concerns the current draft advising on the same four comparisons as other reviewers. The comparison starts at L, offers R, B and the two updates in rotating order, and chooses the lowest squared loss so far, favoring keep then install then return on ties. Advice affects the reviewer's credit only. own starts with the expert reference and offers drafts from this history in order, with transfer of authority. The latest proposal is offered at turn 4 and any empty slots come first. A failed proposal leaves a gap. The separate final evaluation starts with G1 and tests the offers G2 to G5.
Within each path, loss and regret give the mean terminal cost and excess over the hindsight best available choice in millionths. counts gives keep, install, return, proposal available, return available, harmful install, missed install while keeping, harmful return, missed return while keeping, and choices worse than best. The four error counts require a cost gap of at least 0.001. moments has two arrays, proposal then return. Each is the mean product of signal and realized gain against keeping, in thousandths, order gsbfptxhdqrcokmna. Empty groups give zeros.
Each example is [0 for common or 1 for own, action, alternative, signals]. Action and alternative codes are 0 keep, 1 install, 2 return. Signal order is gsbfptxhdqrcokmnaylewj, in thousandths. Selection used the current select score. Examples are not a random sample.
history contains abbreviated past reports in the order received. Each scores a different combination of draft and wave. Use it to recall earlier failures and avoid reacting to a single report. The rows are not matched comparisons.
