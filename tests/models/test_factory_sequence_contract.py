"""Contracts for the pre-trained Factory adapters, without loading checkpoints."""

import json

import pytest

from mcp_tools.models.factory.prediction.sequence_inputs import tokenize_sequence


class Tokenizer:
    def __init__(self, special, truncate=False):
        self.special = special
        self.truncate = truncate

    def __call__(self, batch, **kwargs):
        self.text, = batch
        size = len(self.text.replace(" ", "")) + self.special
        return {"input_ids": [[1] * (size - self.truncate)]}

    def num_special_tokens_to_add(self, pair):
        assert not pair
        return self.special


@pytest.mark.parametrize("key,special,expected", [
    ("prott5", 1, "A C X X X X"),
    ("protbert", 2, "A C X X X X"),
    ("ankh", 1, "ACUZOB"),
    ("esm2", 2, "ACUZOB"),
])
def test_prediction_uses_training_input_format(key, special, expected):
    tokenizer = Tokenizer(special)
    tokenize_sequence(key, "ACUZOB", tokenizer)
    assert tokenizer.text == expected


def test_reject_truncation_even_if_enough_positions_including_special_tokens():
    with pytest.raises(ValueError, match="complete sequence"):
        tokenize_sequence("prott5", "ACDE", Tokenizer(1, truncate=True))


def expand(*records):
    pd = pytest.importorskip("pandas")
    from mcp_tools.common.data_processors import expand_residue_predictions
    return expand_residue_predictions(pd.DataFrame(records)).to_dict("records")


def record(labels, scores, header="row_0"):
    return dict(header=header, sequence="AC", predicted_class=json.dumps(labels),
                probabilities=json.dumps(scores))


@pytest.mark.parametrize("extra", [0, 1, 2])
def test_batch_wrapper_and_trailing_special_positions(extra):
    rows = expand(record([[1, 0] + [0] * extra],
                         [[[0.1, 0.9], [0.8, 0.2]] + [[1, 0]] * extra]))
    assert rows == [
        dict(index=0, residue="A", predicted_label=1, probability=0.9),
        dict(index=1, residue="C", predicted_label=0, probability=0.8),
    ]


def test_preserve_unbatched_probability_matrix_and_multiple_records():
    rows = expand(record([0, 1], [[0.6, 0.4], [0.3, 0.7]]),
                  record([1, 0], [0.8, 0.9], "row_1"))
    assert [r["probability"] for r in rows] == [0.6, 0.7, 0.8, 0.9]
    assert [r["Protein Name"] for r in rows] == ["row_0", "row_0", "row_1", "row_1"]


@pytest.mark.parametrize("labels,scores", [
    ([[0]], [[[1, 0]]]),
    ([0, 1], [0.9]),
    ([[0], [1]], [[1], [1]]),
    ([0, 1], [float("nan"), 1]),
    ([1, 0], [[0.1, 0.9], [1.2, 0.1]]),
])
def test_malformed_results_never_create_a_partial_download(labels, scores):
    with pytest.raises(ValueError):
        expand(record([0, 0], [1, 1]), record(labels, scores, "row_1"))
