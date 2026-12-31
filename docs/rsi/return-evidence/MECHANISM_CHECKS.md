# Checking information and repeated requests

These checks supplement the [public replay](REPLAY.md). The [information comparison](INFORMATION.md) separates elapsed time, a changeable state and access to differences in delayed scores. The [agreement check](SIGNAL.md) asks whether those scores identify losses on a second article. The [repeated requests](REPEATED_INPUTS.md) measure how much two proposals can differ even when they receive identical input. None of the three adds a test to the [primary decision](../common-edit/OUTCOMES.md).

## Synthetic checks

Run the two commands here with Python and NumPy. They need no article, model provider or previously generated response.

```sh
python -B -W error -m unittest -v test_information test_signal test_repeats
python -B -W error check_scale.py
```

The [intervention tests](test_information.py) use separate rules that act on the number of checks, the preceding hit differences or stored values. A change to a delayed observation cannot change a vote at or before that turn. The tests also use programs that can change their state when scores are tied. They verify the two replays, the decomposition, each legal choice and the exported measurements on simulated records. Synthetic article pairs are deliberately reused in this exercise. No performance estimate can be drawn from these records.

The [scale check](check_scale.py) uses invented group memberships and effects. Its dimensions match the two sets of 524 pairs, 369 and 370 groups, and the sizes after the author exclusion. Artificial effects include zeros, opposing signs, one positive observation, a reversal between the first and last six writers and both extremes of the permitted integer range. It compares two ways of computing all three sets of 50,000 resamples per reference and recomputes all 120 means on both samples with rational arithmetic.

## Reading a completed study

Each uppercase argument is the SHA-256 of the named file. Use RESULTS for `results.lock`, GRADES for `signal.lock` and INFORMATION for `information_results.lock`. These readers use the standard library. The first prints a JSON summary.

```sh
python -B -S read_repeats.py RESULTS
python -B -S read_signal.py GRADES
python -B -S read_information.py INFORMATION
```

The [repeated request reader](read_repeats.py) checks which fields changed against the submitted expressions and which scores changed against each writer's mean. The [grade reader](read_signal.py) checks the marginal error counts and the bounds from all possible ways of resolving ties. The [information reader](read_information.py) checks that the original and masked endpoints agree with the primary estimates. It also checks the two error margins, the first turn and the number of changed votes relative to M against the counts fixed before grading.

| File | Unit | Interpretation |
| --- | --- | --- |
| `signal.csv` | Reference, sample, selector, decision comparison and turn | One count and one loss column per combination of target decision class and delayed grade. A loss is a count of hits below the best available alternative. |
| `information_effects.csv` | Reference, sample, selector, edit and writing block | Each `units_` value divided by the denominator gives the precision or signed difference for that replay. Each journal has 60 weight units divided over its retained article pairs. Five lists of 16 positions contribute 80 possible hits per pair. The mean pools twelve equally weighted blocks. |
| `information_transitions.csv` | Reference, sample, selector, edit and turn | Unweighted counts for M and J on the same menus, including changes from each error class to every other. The last six columns count actions differing from M. |

The rows labeled `paired5_minus_shared` are differences of scores or contributions, within the same block and edit. Positive values favor the fifth-generation selector. Multiply fractions by 100 for percentage points. The `interaction` column is already divided between `earlier` and `update` in their contributions. Do not add it again.

## Checks requiring retained numerical inputs

The [vote reconstructions](replay_information.py) run after confirmation of the primary decisions. The first changes the available observations before computing features. The second changes the corresponding fields in an independent interpreter. They must produce the same ordered bytes for every vote. The private file has one byte per choice in the order article pair, writer block, selector, edit, replay setting and turn. Only a fingerprint, dimensions and agreement counts are public.

The [score calculation](score_information.py) follows the primary analysis. It checks legal decisions against the original replays. A second pass counts hits one position at a time, classifies actions separately and reconstructs the journal weights. Raw words, match vectors and the private vote file are not part of the public readback.
