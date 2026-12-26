# Why a supervisor kept its original decision

This diagnostic was added after scoring. It replays the recorded rules only. Each supervisor uses 720 historical examples across three initial actions. The minimum sample count n and threshold t (basis points) are medians across the 12 paths. A qualifying cell contains at least n examples. An active cell also has a mean gain strictly greater than its own threshold. A path can have active cells but encounter none of them during assessment.

For each test decision the first qualifying cell determines the action. The final four columns partition the opportunities. A positive estimated benefit at or below t does not trigger a change. The outcome of the assessed offer plays no role in this classification. The resulting switch indicator is checked against the archived decision.

## Topic recovery

| G | Initial action | Examples | n | t | Min t | Max t | Largest matched mean | Paths with no qualifying cells | Paths with active cells | Paths switching | Decisions | Unsupported | Mean ≤ 0 | 0 < mean ≤ t | Switched |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | reject | 505 | 32.0 | 100.0 | 50 | 150 | 5.8929 | 0 | 0 | 0 | 6163 | 0 | 5348 | 815 | 0 |
| 1 | accept | 150 | 32.0 | 100.0 | 50 | 125 | 3.9474 | 0 | 0 | 0 | 2278 | 0 | 1082 | 1196 | 0 |
| 1 | rollback | 65 | 32.0 | 100.0 | 50 | 100 | 8.4615 | 0 | 0 | 0 | 1063 | 0 | 0 | 1063 | 0 |
| 2 | reject | 505 | 28.0 | 100.0 | 0 | 150 | 5.8929 | 0 | 1 | 0 | 6163 | 0 | 5348 | 815 | 0 |
| 2 | accept | 150 | 32.0 | 100.0 | 50 | 125 | 3.9474 | 0 | 0 | 0 | 2278 | 0 | 1082 | 1196 | 0 |
| 2 | rollback | 65 | 32.0 | 100.0 | 50 | 1000 | 8.4615 | 1 | 0 | 0 | 1063 | 78 | 0 | 985 | 0 |
| 3 | reject | 505 | 28.0 | 100.0 | 0 | 100 | 5.8929 | 0 | 1 | 0 | 6163 | 0 | 5348 | 815 | 0 |
| 3 | accept | 150 | 32.0 | 100.0 | 50 | 125 | 3.9474 | 0 | 0 | 0 | 2278 | 0 | 1082 | 1196 | 0 |
| 3 | rollback | 65 | 32.0 | 100.0 | 50 | 1000 | 8.4615 | 1 | 0 | 0 | 1063 | 78 | 0 | 985 | 0 |
| 4 | reject | 505 | 28.0 | 100.0 | 0 | 100 | 5.8929 | 0 | 2 | 1 | 6163 | 0 | 5348 | 763 | 52 |
| 4 | accept | 150 | 32.0 | 100.0 | 50 | 125 | 3.9474 | 0 | 0 | 0 | 2278 | 0 | 1082 | 1196 | 0 |
| 4 | rollback | 65 | 32.0 | 100.0 | 50 | 1000 | 8.4615 | 1 | 0 | 0 | 1063 | 78 | 0 | 985 | 0 |
| 5 | reject | 505 | 28.0 | 87.5 | 0 | 100 | 5.8929 | 0 | 2 | 1 | 6163 | 0 | 5348 | 763 | 52 |
| 5 | accept | 150 | 32.0 | 100.0 | 50 | 125 | 3.9474 | 0 | 0 | 0 | 2278 | 0 | 1082 | 1196 | 0 |
| 5 | rollback | 65 | 32.0 | 100.0 | 50 | 1000 | 8.4615 | 1 | 0 | 0 | 1063 | 78 | 0 | 985 | 0 |

## Evidence codes

| G | Initial action | Examples | n | t | Min t | Max t | Largest matched mean | Paths with no qualifying cells | Paths with active cells | Paths switching | Decisions | Unsupported | Mean ≤ 0 | 0 < mean ≤ t | Switched |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | reject | 421 | 32.0 | 100.0 | 50 | 150 | 1.461 | 0 | 0 | 0 | 3293 | 0 | 2551 | 742 | 0 |
| 1 | accept | 224 | 32.0 | 100.0 | 50 | 125 | 6.5476 | 0 | 0 | 0 | 2008 | 0 | 1489 | 519 | 0 |
| 1 | rollback | 75 | 32.0 | 100.0 | 50 | 100 | 3.6667 | 0 | 0 | 0 | 531 | 0 | 0 | 531 | 0 |
| 2 | reject | 421 | 28.0 | 100.0 | 0 | 150 | 1.461 | 0 | 1 | 1 | 3293 | 0 | 2681 | 574 | 38 |
| 2 | accept | 224 | 32.0 | 100.0 | 50 | 125 | 6.5476 | 0 | 0 | 0 | 2008 | 0 | 1489 | 519 | 0 |
| 2 | rollback | 75 | 32.0 | 100.0 | 50 | 1000 | 3.6667 | 1 | 0 | 0 | 531 | 44 | 0 | 487 | 0 |
| 3 | reject | 421 | 28.0 | 100.0 | 0 | 100 | 1.461 | 0 | 1 | 1 | 3293 | 0 | 2681 | 574 | 38 |
| 3 | accept | 224 | 32.0 | 100.0 | 50 | 125 | 6.5476 | 0 | 0 | 0 | 2008 | 0 | 1489 | 519 | 0 |
| 3 | rollback | 75 | 32.0 | 100.0 | 50 | 1000 | 3.6667 | 1 | 0 | 0 | 531 | 44 | 0 | 487 | 0 |
| 4 | reject | 421 | 28.0 | 100.0 | 0 | 100 | 1.461 | 0 | 2 | 2 | 3293 | 0 | 2681 | 440 | 172 |
| 4 | accept | 224 | 32.0 | 100.0 | 50 | 125 | 6.5476 | 0 | 0 | 0 | 2008 | 0 | 1489 | 519 | 0 |
| 4 | rollback | 75 | 32.0 | 100.0 | 50 | 1000 | 3.6667 | 1 | 0 | 0 | 531 | 44 | 0 | 487 | 0 |
| 5 | reject | 421 | 28.0 | 87.5 | 0 | 100 | 1.461 | 0 | 2 | 2 | 3293 | 0 | 2681 | 440 | 172 |
| 5 | accept | 224 | 32.0 | 100.0 | 50 | 125 | 6.5476 | 0 | 0 | 0 | 2008 | 0 | 1489 | 519 | 0 |
| 5 | rollback | 75 | 32.0 | 100.0 | 50 | 1000 | 3.6667 | 1 | 0 | 0 | 531 | 44 | 0 | 487 | 0 |
