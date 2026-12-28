# Exploratory diagnosis after the failed support screen

The [locked development report](results.json) showed an advantage for a
fixed character ranker over the average within-menu hindsight bound.
This motivated the following analysis. We already know both the winning
ranker and its average score. An independent reader also checked the
full-library bound and found 13 blocks on which that ranker outscored
all 36 programs. No analysis here can establish that the winner
generalizes. Do not inspect any transfer data.

## Where is an alternative lost?

Partition the 13 deficits by whether any inner ranker option (current,
proposed or displaced) in any historical program could reach the
character ranker's hit count. This separates the action space available
to inner gates from the output of the programs. Include any discrepancy
between availability of the same article pair and availability of the
same or better score. Compare all targets with a strict character lead
on the first support pool against ties and losses at that step.

Replay every recorded version in every arm on the same blocks. Show
the descriptive trajectories and switches. Older histories remain
fixed. These are transfers of different versions, not learning curves
from this corpus.

## Can a new program express the alternative?

Compile a direct specialist for each of the four rankers in the existing
program language. When word ranking is displaced it is accessible by
restoring the earlier ranker. Other specialists propose only their own
ranker, with a positive proposal score and no rollback. Verify on every
block that they always select exactly the intended articles. No new
expression operator, input feature or production change is permitted.

As an exploratory intervention, use the remaining journals in each
leave-one-journal-out fold to choose among (a) the 36 distinct archived
programs, (b) the four specialists and (c) both. Compare an unchanging
starting program and a rule with a history of decisions that can be
reversed. Split the training groups into four waves by descending block
count, balancing the number of blocks and then journal groups, with
position as the final tie break. In each wave evaluate all three
libraries on the same audit data. They have unequal numbers of policy
evaluations. They have equal amounts of labeled literature, not equal
compute. Within each library propose its best eligible challenger on
the current wave. Exclude the current and displaced programs from that
challenge. Keep a stack and choose between keep, install or restore by
the cumulative equal-journal mean, preferring keep then restore then
install on ties. Do not include unoffered programs in the decision.
Also evaluate the best static program per library on all training
groups. Break program ties by archive order of first appearance, then
word, word pair, character and logistic. No choices see the excluded
journal's labels.

At each wave report the score and the counts of each action and of
actual losses to keeping on the excluded journal. Compare the final
score with the best single fixed method, the starting point and the
static selector. Evaluate transferred policies and all updates at
journal level. The folds have overlapping training sets, and programs
were designed with knowledge of these aggregate development outcomes.
An apparent benefit from returning to a fixed method cannot establish
improvement in the ability to learn. Do not use this diagnostic to
relax the original criteria or to make a model request under the
rejected design.
