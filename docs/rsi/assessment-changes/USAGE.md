# Writing opportunities and token use

The [writing experiment](WRITING.md) produced 180 distinct sets of six equations in 60 groups of three requests. Each of the 12 blocks began with a single shared draft. At G2 and G3 each block received three revisions per generation. At G4 a fourth history branched from paired G3 and took the final two reports in the opposite order. Each history had one opportunity per revision.

| Round | New requests | Valid programs | Total tokens | Client reconnects |
| --- | ---: | ---: | ---: | ---: |
| [G1](charges_g1.json) | 12 | 12 | 314,234 | 48 |
| [G2](charges_g2.json) | 36 | 36 | 1,139,477 | 144 |
| [G3](charges_g3.json) | 36 | 36 | 1,175,083 | 144 |
| [G4](charges_g4.json) | 48 | 48 | 1,708,520 | 192 |
| [G5](charges_g5.json) | 48 | 48 | 1,737,974 | 194 |
| [All](usage.json) | 180 | 180 | 6,075,288 | 722 |

All 180 replies passed the numerical grammar and receipt checks. No failed delivery or invalid program was replaced. A reconnection is a client event within a request. It does not indicate a separate opportunity to revise an answer. Across the 168 revisions after G1, the initial forecast, correction, installation, return and example selection expressions each changed 168 times relative to their preceding versions. The credit update changed 166 times. The two unchanged updates occurred under displaced feedback, one at G4 and one at G5. A changed expression need not alter any decision.

## Costs of each history

The following rows include shared ancestors. Comparing the rows estimates the tokens required to obtain an entire series. Adding the rows would count several requests more than once.

| History | New requests after branching | Tokens for those requests | Whole path including ancestors | Input on path | Output on path |
| --- | ---: | ---: | ---: | ---: | ---: |
| Paired | 48 | 1,779,424 | 2,093,658 | 795,761 | 1,297,897 |
| Displaced | 48 | 1,601,847 | 1,916,081 | 778,431 | 1,137,650 |
| Withheld | 48 | 1,433,761 | 1,747,995 | 718,318 | 1,029,677 |
| Reversed order | 24 | 946,022 | 2,113,682 | 763,958 | 1,349,724 |

All four paths contain 60 requests. The 12 G1 requests used 314,234 tokens. The paired path required 345,663 more tokens than withholding the reports. [Comparisons at common allowances](TOKEN_BUDGETS.md) use the completed versions actually available at each budget. They cannot predict how a writer would have responded to an enforced token limit.

## What the client recorded

The local client `codex-cli 0.180.0-alpha.5.1` requested `gpt-6.3-astra` with `ultra` effort for every single-turn assignment. The records do not independently confirm the served model, the reasoning setting or the price. Each request had the same 1,200-second timeout and ceilings of 24,000 ASCII input bytes and 8,000 response characters.

For each request, [the accounting code](resource_use.py) reconstructed total tokens by adding the input and output fields. Input totaled 2,334,152, including 104,832 cached tokens. Output totaled 3,741,136, including 3,703,144 reasoning tokens. These subsets are counted once. The interval between the first reservation and the last completion was 12.17 hours. Concurrent request durations sum to 31.71 hours. These durations do not measure accelerator time.

The records cover the calls in this experiment. The [usage table](usage.json) contains separate totals by generation, by feedback and by path, with edit counts and client timing. The dated inputs, raw client logs and unrestricted provider records are outside the public release.
