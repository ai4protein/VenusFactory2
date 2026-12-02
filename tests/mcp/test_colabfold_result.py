"""Small, ordinary ColabFold result archives exercise selection, ranking, and bounds."""
import io
import tarfile

import pytest

from mcp_tools.tools.database.seq_search import mmseqs2_colabfold as search


def result_archive(files):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz") as archive:
        for name, content in files:
            row = tarfile.TarInfo(name)
            row.size = len(content)
            archive.addfile(row, io.BytesIO(content))
    return data.getvalue()


def alignment(name, e_value):
    return f">{name} 50 0.8 {e_value} 1 4 4 1 4 4\nAAAA\n".encode()


@pytest.mark.parametrize("include_mgnify,expected", [(False, ["u1", "u2"]), (True, ["m1", "u1", "m2"])])
def test_alignment_selection_preserves_ranking_and_uniref_tie_priority(monkeypatch, include_mgnify, expected):
    monkeypatch.setattr(search, "MAX_ALIGNMENT_HITS", 3)
    data = result_archive([
        ("bfd.mgnify30.metaeuk30.smag30.a3m", alignment("m1", 1e-9) + alignment("m2", 1e-4)),
        ("notes/summary.txt", b"summary"),
        ("./uniref.a3m", alignment("u2", 1e-2) + alignment("u1", 1e-4)),
    ])
    hits = search._read_result_hits(io.BytesIO(data), 4, include_mgnify)
    assert [hit["target_id"] for hit in hits] == expected
    assert all(hit["q_cov"] == 100 and hit["aln_len"] == 4 for hit in hits)


def test_exact_alignment_and_member_limits_are_inclusive(monkeypatch):
    content = alignment("u1", 1e-4)
    monkeypatch.setattr(search, "MAX_A3M_BYTES", len(content))
    monkeypatch.setattr(search, "MAX_ARCHIVE_MEMBERS", 1)
    data = result_archive([("uniref.a3m", content)])
    assert search._read_result_hits(io.BytesIO(data), 4, False)[0]["target_id"] == "u1"


@pytest.mark.parametrize("limit,value", [
    ("MAX_DOWNLOAD_BYTES", 12),
    ("MAX_TAR_BYTES", 512),
    ("MAX_A3M_BYTES", 5),
    ("MAX_ARCHIVE_MEMBERS", 1),
])
def test_normal_archive_respects_configured_limits(monkeypatch, limit, value):
    data = result_archive([("notes.txt", b"note"), ("uniref.a3m", alignment("u1", 0.01))])
    monkeypatch.setattr(search, limit, value)
    with pytest.raises(ValueError, match="ColabFold"):
        search._read_result_hits(io.BytesIO(data), 4, False)
