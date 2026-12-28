# Separating additional observations from a better updater

This secondary analysis is fixed during collection, before inspecting
any 2009 endpoint summaries or scores. It changes neither the information
criteria nor the authorization to request authors. Run it even if the
screen fails. It asks how much a **fixed** updating algorithm learns
from more real journal audits. It does not estimate self-improvement.

Use the four existing waves and each wave's two halves. Keep the target
half fixed throughout. For each wave separately take the first quarter,
half, three quarters and all of the support half, rounding down with a
minimum of two journals. Within each selected prefix form a new circular
reassignment, moving each donor's final four outcomes to the next
selected journal. Recompute all four forecast losses on the recipient.
Never disturb target outcomes. Both signals travel together.

Apply four prespecified updaters. The negative control assigns constant
credit and uses only switch-type means. It should have zero F even when
its warm and masked performance differ. Direct ridge and the starting
residual updater are defined in [the main design](design.md). The fourth
uses the same residual updater except that every credit is set to zero
unless the parent made a harmful decision. The unmodified rows still
contribute to the design matrix. Do not select the best method.

Show all curves by endpoint for A, F, C and loss, averaged equally over
the starts and three parents within a journal, and equally across
target journals. Report action changes under the three ablations and
the cost of each kind of decision error. Compare with W, J, H, their
probability average and the winner among the four fixed forecasters on
the same support prefix. Report the frequency with which that static
winner changes under reassignment and its contribution to F.

For each endpoint show the full minus quarter differences of A and F
in Brier units times 10,000. Include descriptive 95 percent percentile
ranges from 10,000 paired target-journal bootstrap replicates within
the four waves. Use the same resamples for all comparisons. These
intervals condition on the observed support prefixes. They do not
incorporate changing training samples, searches over analyses or
author variability. No hypothesis test, arm selection, combined
threshold or claim of independent replication follows from them.
If a prefix already contains the entire support set, preserve the
duplication. If any wave has fewer than two support journals, retain
the failed screen and omit this secondary analysis altogether.
