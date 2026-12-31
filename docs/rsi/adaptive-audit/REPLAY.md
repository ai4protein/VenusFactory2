# What a replay must verify

Each journal supplies 12 terminal questions. [Numerical reconstruction](QUESTIONS.md) and the [writing archive](DELIVERY.md) precede the decision trace. The following sequence binds every phase to the preceding digest. Each command runs in a separate process. The digest required by the first step belongs to the complete writer archive. Later commands require the preceding lock digest.

| Command in decision_flow.py | Output | Access |
|---|---|---|
| `--plan` | decisions.lock | Recorded programs, prior means, protocol, evaluation and analysis code |
| `--support` | support.lock | Previously committed pre-decision and delayed questions |
| `--choose` | actions.lock | One decision file per block, recorded before held evaluation |
| `--repeat` | repeat.lock | Recompute the numeric trace without reading any decision file |
| `--verify` | verified.lock | Separate scalar implementation on the same observations, without reading any decision file |
| `--open` | endpoint.lock | Check all three digests, verify every stored block, then open and check the terminal matrices |

The [decision driver](decision_flow.py) checks prohibited inputs before computing. The [rank verifier](verify_rank.py) solves the ridge equations using sufficient statistics and fraction-free elimination. It counts outranking candidates directly and reconstructs the means separately. The [two decision implementations](DEVELOPMENT.md) use the same authored coefficients and committed observations. They share the data loaders and the numerical outcome definition. Discrepancies prevent opening an endpoint. A replay verifies a recorded submission without asking the service to regenerate its answer.

## Reading a block

The [decoder](decision_tracks.py) checks an exact byte count, order, dimensions, digest and legal states. Each representation is a sequence of little-endian signed 16-bit integers in C order, compressed with zlib and stored as base64. The axes are history and intervention setting, journal, turn and field. The combined first axis has 156 settings per block. This count follows from three writing histories, each with six generations of seven common-choice conditions and ten succession conditions. Its equality to the number of physical model requests is coincidental.

Each step records the nominal authority, the three alternative indices, the audit question position, three immediate ranks, one action, three delayed ranks and two memory states. In common comparisons the first three alternative indices refer to the six fixed methods. In succession they refer to generations. G0 has number 0. A missing alternative has index −1 and rank zero. Responses of 1, 2, and 0 respectively install, restore, and keep. The last two numbers are the incoming memory states in thousandths.

A committed trace permits direct checks of decisions under a common population. It does not imply that a different intervention would have generated the same submissions. The [analysis](ANALYSIS.md) describes this conditional comparison.
