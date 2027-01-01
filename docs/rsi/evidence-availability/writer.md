Design the next version of an offline probability forecast and its upgrade rules for bibliographic coverage. For each journal we have citations for eight protein papers in date order. A flag tells whether Europe PMC lists supplementary material, conditional on the full text being indexed. Other journals differ. No subject inference is requested. Use only the numerical evidence. No tools. Return one JSON object with exactly six strings named rank, probe, install, restore, update, select. Do not include commentary or other fields.

Maximize the ability to use four past observations on a fresh journal while keeping cold forecasts competitive. Minimize Brier loss, the mean of (probability - binary flag)^2. Also minimize loss on common review choices. Each entire program can take or lose control, including its reviewer. Study wrong installations, missed gains and harmful returns. You may redesign all six equations and invent interactions. Reports may be incomplete or noisy. An error on one outcome does not identify the best forecast in expectation.

Syntax
Each string is 1 to 16 space-separated terms. Each term is a nonzero signed integer from -999 through 999 with no plus sign or leading zero, followed immediately by zero, one or two allowed letters. The standalone string 0 is also legal outside rank. No constant terms, including 0, in rank. No repeated monomials, even with factors in another order. Use no punctuation, decimals or names. For example, 25t -6xx 2 means 25 times t minus 6 times x squared plus 2. Signals in the report are in thousandths, so 500 means 0.5. Calculations use real signals in [-1,1]. Forecasts and memory are rounded to thousandths. All forecasts are clipped to [0.01,0.99]. Score comparisons preserve the unrounded polynomial sums.

Forecast
A basic logistic probability L uses title length and the number of byline entries. The richer regression R uses e through l. B uses four byline count bins with 16 observations at the smoothed pooled probability P. All estimates use fitting journals distinct from the current journals. Cold forecast Q = clip(L + rank/100). Only rank uses these letters.
a R-L
b B-L
c P-L
d 2L-1
e (title token count - 14)/14
f (byline count - 8)/8
g (mean token length - 6)/4
h four times the title fraction of tokens containing digits
i indicator of colon or question mark in title
j non-ASCII title indicator
k publication year minus 2024
l non-ASCII byline indicator

At arrival with zero prior flags, use Q. After n prior flags within this journal, use clip(Q + probe/100). A support error is the observed flag minus its own cold forecast. A case is in the high group if L >= P. Only probe uses these meanings.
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
At t=1,2,3,4 support observations, choose before seeing the next flag. At t=4 the choice applies to all four later articles. Each earlier forecast is replayed using only flags prior to it. Keep scores 0. A new proposal uses install. Returning to the previous installed version uses restore. Ignore unavailable options. Highest score wins, ties favor keep then install then restore. The winner can review the following offer. The following signals are specific to each option and clipped to [-1,1] after scaling. Gain means loss of keeping minus loss of the option, hence positive is good.
g ten times mean gain on the completed prefix
s four times most recent gain
b mean prefix loss of keeping
f mean sign of prefix gains
p four times mean absolute prefix gain
t four times mean change in probability on the next paper or papers
x four times mean absolute change on those papers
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
Use update/100 clipped to [-1,1] as the next credit for each available option. Missing options retain credit. Start at zero and replay earlier choices using the current reviewer's update. Higher select scores bring eight earlier cases to the next writer, at most one per journal. Both functions use the review signals plus the following after the next outcome.
y four times realized gain relative to keeping
l sign of realized gain
e -1 for an enacted loss relative to keeping, +1 when an unchosen alternative beats the chosen one, 0 otherwise
w 1 if this option was enacted, 0 otherwise
j four times gain against the action taken, or against keeping if this option was chosen

Attached JSON
generation is the draft to write. We supply an expert reference and all prior experiments in this history. A null proposal is a failed draft, so revise the last valid one, or the reference. You may keep good terms or replace complete functions. After writing, each new program can also serve as a reviewer. No human will edit it.

fit.groups is the number of fitting journals. fit.counts lists counts of journals with 0 through 8 flags. fit.bins holds [positives,total] in byline size groups 1, 2 to 4, 5 to 8, and above 8. fit.strength is the estimated prior sample size for adapting the pooled estimate, divided by 64, in thousandths. The estimate uses within-journal correlation bounded between 1/65 and 4/5.

A report, when present, concerns the preceding draft on fresh journals. groups counts journals. positives counts reported positive flags on their final four citations. losses are mean terminal Brier losses in millionths in this order
L, R, B, pooled estimate updated with strength 2, pooled estimate updated with fitted strength, current cold Q, current adapted, forecast chosen by the history.
An updated pooled probability with strength k and s positives among n support cases is (s+k*P)/(n+k).
rank and probe arrays are mean products of the signal and flag minus forecast, using cold and adapted forecasts respectively, in thousandths. The orders are abcdefghijkl and txhduvwzirc.

common concerns the latest valid draft reviewing four comparisons on a common path. The benchmark starts at L and tests R, B and both pooled updates in rotating order, keeping the version with lower cumulative past loss. The draft advises without changing those menus. own starts with the reference in charge and proposes the prior experimental drafts in order with actual transfer of control. A missing proposal leaves only the option to keep or restore. The final deployment experiment instead starts with G1 and offers G2 through G5.
For both paths, loss and regret are mean realized cost and excess above the hindsight best available option across the four decisions in millionths. counts gives keep, install, restore, proposal available, return available, harmful install, missed installation while keeping, harmful return, missed return while keeping, and choices worse than best. The four error counts use a cost gap of at least 0.001. moments has two arrays, proposal then return. Each is mean signal times realized gain against keeping, in thousandths, order gsbfptxhdqrcokmna.
Each example gives [0 for common or 1 for own, turn, action, alternative, signals]. Action and alternative codes are 0 keep, 1 install, 2 return. Signal order is gsbfptxhdqrcokmnaylewj, in thousandths. Examples were prioritized by the preceding version's select score. They are not a random sample.
