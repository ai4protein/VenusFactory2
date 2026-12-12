"""End-to-end identity checks across the Model Plaza / advanced tools boundary."""
import pytest

from backend.web_v2 import advanced_tools_api as advanced
from backend.web_v2.model_platform import Platform


@pytest.fixture
def platform(tmp_path):
    return Platform(tmp_path / 'plaza')


def run(platform, monkeypatch, adapter, rows, output, column='sequence'):
    calls = []

    async def predict(body):
        calls.append(body.sequence)
        return {'table': output}

    operation = 'run_protein_function' if adapter == 'function' else 'run_functional_residue'
    monkeypatch.setattr(advanced, operation, predict)
    card = {'adapter': adapter, 'task': 'test', 'model': 'mock', 'dataset': 'test'}
    results = platform.run_existing(card, {'kind': 'table', 'rows': rows}, {'sequence_column': column})
    return calls, results


def test_fasta_labels_and_out_of_order_predictions(platform, monkeypatch):
    uploaded = platform.upload('test', 'sample.fasta', b'>first record\nACD\n>second record\nACD\n')
    rows = platform.owned('datasets', uploaded['id'], 'test')['rows']
    output = [{'Protein Name': 'row_1', 'Sequence': 'ACD', 'rank': 2},
              {'Protein Name': 'row_0', 'Sequence': 'ACD', 'rank': 1}]
    calls, result = run(platform, monkeypatch, 'function', rows, output)
    assert calls == ['>row_0\nACD\n>row_1\nACD']
    assert [r['rank'] for r in result] == [1, 2]
    assert [r['Protein Name'] for r in result] == [r['id'] for r in rows]


def test_display_names_never_enter_fasta(platform, monkeypatch):
    rows = [{'name': 'one\n>extra', 'input': ' ac\nd '}, {'name': 0, 'input': 'FG'}]
    output = [{'Protein Name': 'row_0', 'Sequence': 'ACD'},
              {'Protein Name': 'row_1', 'Sequence': 'FG'}]
    calls, result = run(platform, monkeypatch, 'function', rows, output, 'input')
    assert calls == ['>row_0\nACD\n>row_1\nFG']
    assert [r['Protein Name'] for r in result] == ['one\n>extra', '0']
    with pytest.raises(ValueError, match='one protein sequence'):
        run(platform, monkeypatch, 'function', [{'sequence': 'AC\n>extra\nFG'}], output)


@pytest.mark.parametrize('output', [
    [{'Protein Name': 'row_0', 'Sequence': 'AC'}],
    [{'Protein Name': 'row_1', 'Sequence': 'AC'}] * 2,
    [{'Protein Name': 'row_0', 'Sequence': 'FA'}, {'Protein Name': 'row_1', 'Sequence': 'AC'}],
    [{'Protein Name': 'row_0', 'Sequence': 'AC'}, {'Protein Name': 'row_2', 'Sequence': 'FA'}],
])
def test_invalid_sequence_results_are_not_silently_merged(platform, monkeypatch, output):
    with pytest.raises(ValueError):
        run(platform, monkeypatch, 'function', [{'sequence': 'AC'}, {'sequence': 'FA'}], output)


def test_residue_results_keep_original_record_and_position(platform, monkeypatch):
    rows = [{'id': 'same', 'sequence': 'AG'}, {'id': 'same', 'sequence': 'F'}]
    output = [{'Protein Name': 'row_1', 'Position': 0, 'Residue': 'F'},
              {'Protein Name': 'row_0', 'Position': 1, 'Residue': 'G'},
              {'Protein Name': 'row_0', 'Position': 0, 'Residue': 'A'}]
    _, result = run(platform, monkeypatch, 'residue', rows, output)
    assert [(r['sequence_index'], r['Position']) for r in result] == [(1, 0), (1, 1), (2, 0)]
    assert [r['Protein Name'] for r in result] == ['same'] * 3
    legacy = [{'Position': 0, 'Residue': 'A'}, {'Position': 1, 'Residue': 'G'}]
    assert run(platform, monkeypatch, 'residue', rows[:1], legacy)[1] == legacy
    with pytest.raises(ValueError, match='identifier'):
        run(platform, monkeypatch, 'residue', rows, legacy)


@pytest.mark.parametrize('output', [
    [{'Position': 0, 'Residue': 'A'}],
    [{'Position': 0, 'Residue': 'A'}, {'Position': 0, 'Residue': 'G'}],
    [{'Position': 0, 'Residue': 'G'}, {'Position': 1, 'Residue': 'A'}],
])
def test_missing_or_misaligned_residues_are_rejected(platform, monkeypatch, output):
    with pytest.raises(ValueError):
        run(platform, monkeypatch, 'residue', [{'sequence': 'AG'}], output)
