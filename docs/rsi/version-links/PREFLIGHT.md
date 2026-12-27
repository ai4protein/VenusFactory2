# Synthetic request check

The [fixed test](CALIBRATION.md) comprised one single request, a concurrent wave of three and one single request. All five were reserved once, returned a parseable restricted numerical expression, reported token use and had a completion event by the 360-second reference point. Four different formula digests occurred. The same public template and synthetic rows supplied the five requests. None is eligible for the article study.

| Slot | Elapsed seconds | Input plus output tokens |
|---|---:|---:|
| Single A | 109.22 | 15,605 |
| Parallel A | 109.89 | 15,824 |
| Parallel B | 106.42 | 15,516 |
| Parallel C | 111.11 | 15,723 |
| Single B | 110.37 | 15,713 |

The [receipts](calibration.json) record 74,841 input and 3,540 output tokens, including 2,765 reasoning tokens in the output and no reported cached input. The total is 78,381. All requests used local Codex CLI 0.180.0-alpha.5.1 and requested gpt-6.3-astra with ultra effort. Each recorded four reconnect notices and an HTTPS fallback. There was no reported backend model or monetary cost. All delivered within the old time limit. This observation does not measure the effect of extending the limit, identify the cause of earlier failures or establish reliable delivery on a different workload.

The independent [event check](check_calibration.py) first compared a six-decimal elapsed time to the unrounded completion measurement exactly. It rejected that representation. The final check compares the two at the recorded precision and uses the unrounded observation for the 360-second indicator. The original records and cutoff did not change. Public replay checks the numerical and timing projection. Only a holder of the private answers can reparse them.

## Collection boundaries

A supplemental [schema check](probe.py) repeats the excluded 2018 lookups, requires the same original identifiers and adds title and DOI fingerprints using the development normalization. It yielded [32 distinct keys](probe_aliases.json), including the original and extra aliases. The journal exclusion also checks the [NLM identifier for eLife](https://www.ncbi.nlm.nih.gov/nlmcatalog/101579614). The frozen projector flags missing or invalid identifiers on the target relationship and stores other well-formed cross-source identifiers. A malformed identifier on a different relationship may escape this screen. The projector cannot verify unreported versions, links or journal renaming.

Article projections contain deterministic hashes and anonymous term sequences. They remain private because a public catalogue can be searched to associate a fingerprint with an article. Only aggregate findings, schemas and integrity digests are intended for release.
