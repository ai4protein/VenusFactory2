# Offline assessment study

See the [question](QUESTION.md), [time split](COHORT.md) and [admission decision](DESIGN.md). The routines in this directory are for an offline retrospective study. They do not connect to a provider, fetch publisher data or change Scientist's service settings.

## Public checks

Use an unoptimized interpreter from the repository checkout, starting in this directory. The following commands use the Python standard library. They require no article archive.

```sh
python -B -S -m unittest -q test_admission
(cd source && python -B -S -m unittest discover -q)
```

The admission tests include synthetic dates with same-day ties, a missing initial position in the fitting sample, all four offer orders, alternative prefixes and differences at the opportunity boundary. The source tests exercise the XML readers and date allocation. Two tests originally stopped before any real outcomes were read. At a cold start the crosscheck tried to add a float from an empty sum to a decimal. It now uses an exact rational residual, including for an empty sequence. The initial version of the crosscheck had SHA-256 `679e8a1841ccb6ce0962a3e52f8a8b270ca661871d2abed0a87232582c9eb4e6`.

## Reproducing the input screen

With a local Git repository containing the [pinned tree](source/file_index.py), its two Reviewed Preprints for the 12 format pairs, the unreserved first versions and the relevant second versions, check the primary screen from this directory.

```sh
python -B -S source/count_pairs.py "$VF2_REVIEW_XML/xml.git" --compare source/pairs.json
```

The full input screen requires the private historical inventories. After reproducing [the exclusion rule](COHORT.md), order the eligible entries by the zero-based position among the 3,886 first versions in `file_index.select`. Store triples of this position, the ordinal of the first date, and the ordinal of the second date in a single array called `chronology.local`. Use Python date ordinals, compact ASCII JSON with no spaces, no BOM and a single trailing LF. Its SHA-256 must match [the calendar commitment](source/capacity.json). This provides an input consistency check. A hash alone cannot reconstruct the historical exclusions.

Keep the two absolute directories `VF2_REVIEW_XML` and `VF2_REVIEW_CACHE` outside the repository. The former contains the local bare repository `xml.git` and the latter contains the private calendar. For source-backed checks use Git with `--no-lazy-fetch`. Missing objects are errors. Do not use a checkout with untrusted local configuration.

## Development gate

```sh
python -B -S admission.py admit
python -B -S admission.py recheck
```

The first command creates `development.local` and `admission.json` in the cache, refusing to overwrite existing files. The second rereads the same 280 pairs and recomputes the decision. It does not draw another sample. Only dated completions through the teaching cutoff may be read here. A negative decision is a valid result.

[The first reader](intake.py) counts words with a Unicode regular expression and [a second projection](source/second_fields.py) groups consecutive alphanumerics. Count `referee-report` and `author-comment` roles only among immediate sub-articles of version one. In the [fitted reference](reference.py), shrink towards the unrounded pooled rate. Round position rates before the sequential updates and regressions before the average. [The numerical check](independent.py) refits with 48-digit decimal arithmetic, reassigns neighbours by day and replays the comparison path. For the two named alternatives, count an error of commission only when that alternative is chosen and loses to keeping by at least 0.001. Count a refusal only when the reviewer keeps and the alternative would gain at least 0.001. The count of erroneous keeps is the union of the two refusals. A poor choice between two beneficial alternatives can have regret even when it does not meet these error definitions.

The Git commits in this series establish an order of computation. They do not constitute independent registration. Never publish the individual records, anonymous-key mapping, private caches, manuscript content or system logs as part of this checkout.
