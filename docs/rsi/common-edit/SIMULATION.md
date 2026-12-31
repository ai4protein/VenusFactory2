# Checks before any new editor request

## Data separation

The [sample reader](sample_articles.py) first resolves identity and journal eligibility. Only an eligible sample can enter [feature projection](projection.py). A second [allocation](check_allocation.py) uses union-find over the entire set of records, including those later excluded. A second [word reader](read_positions.py) scans characters and computes features with rational arithmetic. It verifies each anonymous input. A reference match is made only in the authorized role. Reversing the source order cannot change which article supplies a measurement.

The [teaching checks](TEACHING.md) use no assessment matches. A [selector comparison](match_editors.py) must establish that the numerical prompts can differ before assignments are allowed. The [controlled schedule](WRITING.md) requires two rounds in order and independently checks second-round examples. A simulated failure of the first edit leaves the offer absent, uses the original program for teaching and preserves the second opportunity.

## End-to-end numerical exercise

[The simulation](rehearse_edits.py) uses generated integer inputs. It assigns 216 synthetic response records in 72 batches to exercise two writing rounds and nine conditions. The generator supplies 31 absent deliveries, 32 invalid responses and 153 valid edits, including repeated programs and maximal expression lengths. These frequencies were chosen to test the readers. No response in this exercise was obtained from a model. The longest request was 8,110 ASCII bytes.

Both simulated panels have 48 pairs in 24 journal groups. Twelve blocks of writing histories give 1,152 block-by-pair evaluations. For each one, the [first procedure](edit_choices.py) recovers hypothetical votes on demand while the [second](read_choices.py) updates all eligible reviewers on every completed menu. The last reviewer transition cannot affect any later choice. All traces, short lists and the first-turn equality check agree. The shared trace digest is `1889c92558db40549a8f0dea19964359a2cebb3b02061fd15e431680e7c42566`.

Target matches are generated after this agreement check. Every simulated contrast fell inside its paired bounds where these apply. The [first scoring program](decision_quality.py) identifies opportunity counts, error types, repairs and newly introduced errors. The [second program](read_quality.py) rederives all endpoint differences from the selected indices and menu alternatives. Their values agree. Both panels use the full [resampling plan](OUTCOMES.md). The [first implementation](edit_statistics.py) uses multiplicities. The [readback](read_statistics.py) accumulates individual sampled rows and columns and independently recovers all 50,000 draws per distribution, deletion ranges and decisions.

Run the checks from this directory in a Python environment with NumPy. The [record](rehearsal.json) contains only artificial quantities and digests.

```sh
python -B -W error -m unittest discover -v
python -B -W error rehearse_edits.py --check
```

The simulated exercise cannot meet a sample requirement, justify a change in a selection criterion, or estimate an effect of feedback. The published working records for the real study are separate.
