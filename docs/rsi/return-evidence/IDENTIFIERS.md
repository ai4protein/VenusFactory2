# Reading article numbers

The [calendar query](calendar.lock) for day zero returned HTTP 200 and 455 MED rows. The first parser allowed only the fields `id` and `source`. It stopped on the additional identifier fields. The retained failed log has SHA-256 `080354aa5cd487a6ecfa99caa24dbe6d5c99dd23dd94e83ab2a05299e6f74e86`. No other date was queried before this review.

All 455 identifiers agreed with the separate PMID field. Of these, 252 also reported a PMC identifier and a list of full text identifiers containing that same value. The other 203 supplied only the PMID alias. The [new reader](article_numbers.py) requires PMID agreement, checks the optional archive identifiers and projects each row to the two keys that the original parser reads. The first successful response is pinned and replayed without another request.

Dates, request bytes, attempt limits, pagination, inclusion, exclusions, ordering and monthly limits are unchanged. The original files and request ledger remain in force. No new publication field can enter the draw. Stop on any unknown key in a listing row or any identifier discrepancy.
