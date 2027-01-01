# Equal writing opportunities and measured use

Each of the nine procedures for choosing examples had two edits in each of twelve writing blocks. Each call received six examples. Both [rounds](WRITING.md) used the same local client, command, response format and limits. Each of the 216 slots produced one valid set of six expressions. No slot was replaced. The table separates the amount of computation used from the number of opportunities.

| Selector | Calls | First edit tokens | Second edit tokens | Input tokens | Output tokens | Total tokens | Sum of call times (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 24 | 277,037 | 288,133 | 281,127 | 284,043 | 565,170 | 7,850.3 |
| Shared G1 | 24 | 282,227 | 294,880 | 281,136 | 295,971 | 577,107 | 8,083.8 |
| Paired G2 | 24 | 270,407 | 313,906 | 281,186 | 303,127 | 584,313 | 8,268.0 |
| Paired G3 | 24 | 275,203 | 308,619 | 281,210 | 302,612 | 583,822 | 8,246.2 |
| Paired G4 | 24 | 256,710 | 289,079 | 281,148 | 264,641 | 545,789 | 7,488.2 |
| Paired G5 | 24 | 258,518 | 287,691 | 281,156 | 265,053 | 546,209 | 7,468.3 |
| Displaced G5 | 24 | 269,154 | 305,575 | 281,246 | 293,483 | 574,729 | 8,050.2 |
| Withheld G5 | 24 | 273,052 | 294,758 | 281,022 | 286,788 | 567,810 | 7,942.0 |
| Fixed regret | 24 | 276,318 | 295,338 | 281,105 | 290,551 | 571,656 | 8,013.5 |
| All selectors | 216 | 2,438,626 | 2,677,979 | 2,530,336 | 2,586,269 | 5,116,605 | 71,410.5 |

The [first ledger](charged_one.json) records 2,438,626 tokens and the [second ledger](charged_two.json) records 2,677,979. The total includes 336,384 cached input tokens and 2,538,811 reasoning tokens within output. All 216 calls reported their token counts. None reported a price. Each recorded four reconnect events. The 864 events did not create additional study slots. The records cannot establish how much computation the service performed internally.

Three calls could overlap within a batch. From first reservation to last closure, the first round lasted 12,569.9 seconds and the second lasted 14,292.7 seconds. The sum of individual call times in the table includes simultaneous work. The time between rounds is excluded.

| Quantity per request | First edit, minimum to maximum | Second edit, minimum to maximum |
| --- | ---: | ---: |
| Input bytes | 7,419 to 7,529 | 7,552 to 7,839 |
| Response characters | 312 to 419 | 320 to 446 |
| Time in seconds | 201.0 to 413.4 | 233.2 to 522.9 |
| Total tokens | 17,248 to 27,643 | 19,081 to 33,565 |

The [first assignment](messages_one.lock) contained 72 distinct requests. The [second](messages_two.lock) contained 108. Repeated first requests within a block let us measure variation between calls with [identical inputs](REPEATED_INPUTS.md). The second request included the first program from its own assignment and comparisons from the second teaching sample. Differences in second edits can reflect both changes.

## Equal inputs can lead to different programs

There were 432 pairs of selectors within a writing block per round, counting all 36 combinations in each of twelve blocks. The [assignment check](assignments.json) found 56 pairs with identical first requests. In each of those 56 comparisons all six submitted strings differed. No two second requests were identical, although two comparisons showed the same multiset of examples. Several comparisons can share a call. The 56 comparisons are therefore dependent.

In both rounds the 108 returned programs contained 108 different expressions for each of the six fields. All revised every field of the program supplied to that request. Across the installation and return expressions, all 216 submissions referenced an earlier comparison, the count of earlier checks and at least one memory value. Every update used at least one field derived from the new delayed outcome. These observations concern the strings in the assigned programs. A difference in coefficients can leave every ranking or vote unchanged. The [controlled replays](INFORMATION.md) measure when the differences in delayed scores actually affect votes.

## What the client verifies

Every request used `codex-cli 0.180.0-alpha.5.1` with requested model `gpt-6.3-astra` and reasoning effort `ultra`. Neither the model identity nor the reasoning setting was independently confirmed by the provider. The limits were 1,200 seconds, 24,000 ASCII input bytes and 8,000 response characters. Actual token use could vary across calls. The [independent reader](meter_reader.py) checks the totals for all nine selectors, the 36 batches per round, the order and the absence of reused receipts across rounds. See [the first check](verified_one.lock) and [the second check](verified_two.lock).

The following commands operate on the public records in this directory. They require only Python's standard library.

```sh
python -B -S meter_reader.py --check one 21269aad257089520a178a2442b293fee0210f4b37fcfaf9179ea8f990a8efc6
python -B -S meter_reader.py --check two 27bde584fbf6d037ce248646a0d9b700bfe696590cfdfe53a0a3bccdacf3d3fc
```
