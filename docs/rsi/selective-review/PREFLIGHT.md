# Before model calls

The first synthetic blind-label test failed before any model requests.
The fixture repeated the same list four times. Deep copying the entire
fixture preserved those aliases, so masking an unread position also erased
an observed value in a different pool. Allocating a separate list to each
pool corrected the fixture. The masking test then reproduced the identical
choices, estimated gains and inherited state without any unread labels.
All twelve study tests and sixteen session and command tests passed.
The controller and sampling logic did not change during that correction.

The model job reads the four historical development windows. The external
projection and evaluation remain separate. The executable program hash
at launch is `219c74f61d9a9cd8bc2f0b00e4160a561f3df337ae1c665211a17439c1082c51`.
