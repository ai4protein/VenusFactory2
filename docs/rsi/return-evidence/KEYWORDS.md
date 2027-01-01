# Empty entries in a list of keywords

The [initial reader](sampling.lock) stopped at a non-string keyword during metadata screening. The first allocation log has SHA-256 `e9ce7ea463f2844b5a55baad9526e123f0bfa6169b4acfdac7d847db8aa781f0`. Neither a roster nor an allocation report had been written. The initial files are preserved in revision `28850386165d0f209b6c3041ad398c180b57a6b1`.

The 28,545 retained metadata records contained 125,466 keyword strings and 17 JSON nulls. Sixteen lists with a null also contained at least one nonempty string. One contained no nonempty string. This count used field types and the presence of text only. No word was matched to an abstract. The publication type and full text identifier lists contained strings only.

A null contributes no text. The [revised reader](metadata_fields.py) skips it in the keyword list alone and still rejects any other non-string value. Both [word readers](test_keyword_entries.py) retain existing strings in order. At least one keyword must remain nonempty after cleaning under the [original criterion](FIELDS.md). A record with no such entry fails that criterion, even if an earlier exclusion also applies. No substitute keyword or article is introduced.

The new sampling commitment checks the original input, exclusions, ordering and all unaffected files against the original hashes. The second reader checks the same sampling commitment when reconstructing its inputs. Neither assessment, its required size, the observation budget, the distribution of examples nor any decision rule changes. All observations are replayed from the original [metadata responses](received.json).
