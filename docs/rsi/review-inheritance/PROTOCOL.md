# Independent inheritance of the terminal review

## Motivation and scope

The [passage assessment](../passage-transfer/results.md) identified an ambiguity. A fixed calibration block and a common initial gate forced every fitted terminal rule to coincide. More gains from withdrawal could arise simply because more proposals entered trial. Here a generation can change the family of terminal decisions on exactly the same trials. This new development run uses no article text. It has no access to a new evaluation panel. A separate evaluation specification must precede any transfer scoring. Previously evaluated topics are development data.

## Historical episodes

Use the 78 physical offers from the [two-period study](../trial-learning/README.md). For each of six paths, sort groups within each of the 2025 and 2024 citation panels and the broad indexing panel by SHA-256 of `review-v1|folder|path|topic`. Take 75, 75 and 90 groups, respectively. Assign by zero-based rank modulo 15 to form 15 ordered batches. Each batch has 16 groups of six queries. Each query supplies one ordered triple of gains per offer as in the [passage protocol](../passage-transfer/PROTOCOL.md). No permutation is added. Keep failures at their parent, ties, repeated rules and harmful offers. Every arm sees 7,488 opportunities per batch. Groups are disjoint within a path and can recur across paths. These three panels use different kinds of credit.

## Programs and actions

The initial gate is x > 0 in every condition. A refusal cannot be reversed. With trial underway, a generator chooses how to review after observing y. It sets a base carry weight, a cutoff, a direction for changing both, up to four rectangular regions with additive offsets and slopes, and a history window of one to four rounds. At step j, clip the carry weight to [0, 100]. The cutoff is the base plus j times the direction and all active regional shifts. With overlapping regions their contributions add. Continue if the weighted mean of x and y strictly exceeds this cutoff. For ties withdraw. A fixed initial generator uses carry 50 and a zero threshold everywhere.

Use steps 0, −1, 1, −2, 2 in that order. Select the first minimum of total terminal opportunity loss on the available prior batches within the window. Without any observations use step zero. Repeated positions consume a slot. All numerators are in signed basis points. Loss during trial and missed gains after refusal do not depend on review and cancel when comparing two terminal rules. Every round fits the parent and proposal on completed episodes alone. No natural language from the response enters subsequent prompts.

Each path starts with a shared G1 proposal. Install it for initialization, keeping the original generator on failure. From G2 to G5, use three consecutive fresh development batches A, B and C per round. Compute the reduction in terminal loss of the proposed rule compared with the parent on each batch. A fixed outer selector requires strictly positive savings on A for provisional use in B. Require strictly positive cumulative savings on A and B to continue in C and retain the proposal. Failure, rejection and rollback preserve the parent. C cannot affect the current selection. This supervisor is fixed to isolate learning of the terminal review on the bibliographic decisions. It is not evidence of improvement in the supervisor itself.

## Factorial controls

Cross inheritance versus reset with feedback versus state alone. Inheritance starts each round with the previously retained generator. Reset starts each round from the shared G1 generator. The output of a reset round can be evaluated at that checkpoint but cannot replace the G1 starting point in later rounds. All arms may calibrate on actual past batches. State sees the current parent and step. Feedback additionally receives numerical history of the past round actions, full proposal savings and costs assigned to the rules in use, stratified by the sign of y for admitted trials. The reset arm has no earlier proposed programs in the history. Each arm's actual history can diverge after different choices.

## Resources and preservation

Use the local desktop Codex profile requesting gpt-6.3-astra and ultra effort. One logical proposal per path, arm and round, 120 in total. Request identical prompts once and link every recipient, including shared failures. Within a round rotate arm priority by path and generation. A single physical request has a 360-second limit, a maximum of 8,000 response characters and no tools. There are no replacement draws. Store every receipt, error, known token breakdown and any missing counter. If all requests in a round fail, retain that round and report the interruption. The budget controls opportunity, prior data and positions per search. It does not equalize actual tokens, arithmetic across distinct programs or elapsed time. No production default changes.
