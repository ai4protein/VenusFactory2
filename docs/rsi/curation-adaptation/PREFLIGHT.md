# Numerical conventions and preflight

An episode gives lists of length 16. A controlled comparison uses 12 selections for three menus and four turns, eight for the two other menus, four for one menu and three for the final step across all menus. A single end result uses one list. We represent all these means exactly in units of 1/384, the reciprocal of 16 times the least common multiple of 12, 8, 4, 3 and 1. Within a pair, both gains and overlap limits use the same integer units. For changes relative to other writing arms the G5 paths are paired across arms, and the shared G1 paths cancel. For a change in the value of delayed observations, sum the bounds for the full-history and masked comparisons. A sum of bounds can exceed one. This is a deterministic inequality, with no probability attached.

The frozen paths include three evolving runs for each block and article pair, eight fixed decision controls per menu and 162 restarts (three menus, three sources of rules, six generations and three conditions). Missing responses do not create a replacement opportunity. Exact repeats keep their own indices when valid. Controls include two separate fits that require no online decisions. Each controlled restart begins at the initial ranker and replays all five offers, even when testing an earlier revision. The names G0 to G5 in a controlled comparison identify the revision held constant, not the number of turns since its installation.

## Preflight observations

The synthetic 156-response schedule included 125 valid programs, 16 unavailable responses and 15 invalid programs. Its longest message had 11,516 ASCII bytes. This is a test fixture. The [size test](test_writing_schedule.py) also substitutes maximal legal expression lengths and extreme signed representations in all numeric positions. The fixed and changing histories use no article identifiers, words, article bodies or bibliographic records.

Two earlier checks failed before any experimental authoring or assessment.

- The first [all-positive synthetic check](test_paired_comparisons.py) returned 128 instead of 192 units for an eight-selection mean. The integer divisor for twelve selections truncated the scale. The common denominator above restores unit precision in every case. The regression checks include disjoint selections at each of the five lengths and complete agreement. Original log SHA-256 `49eb71d0085fcf22d8554839caf8e7bcdd47db5958c7d99befbbfc9c161fb7d7`.
- The first [synthetic menu test](test_sealed_routes.py) generated a zero constant inside a polynomial. The parser correctly rejected it. The fixture now generates odd constant terms and the parser is unchanged. Original log SHA-256 `0a8189e8ec70f841262485d73259d06ca3fb9ec8b0a18be645cc81c45480f25e`.

The teaching summary and the two controls were calculated on the initial 30 fitting articles. Values below identify their numerical representations, stored as canonical JSON followed by a line feed.

| Object | SHA-256 |
| --- | --- |
| Teaching summary | `2d2c8e025bafa97d25f5eb08ef73958296288ef6bd954632809f0fb831093aa5` |
| Linear coefficients | `efec5b907eba69ebae26cbcee482b97e0c4a4db9e152f3d557415c956fef4429` |
| Quadratic coefficients | `4fe1b1cfb3c1b753ce2527754e1123cf7e62535f1c0865cb7c084c3c7a30e59e` |
