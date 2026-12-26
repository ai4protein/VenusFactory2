"""Synthetic structural checks without abstracts, model calls or effectiveness metrics."""
import csv
from hashlib import sha256
import json

import pytest

from scripts.evidence_lab.check_screen_corpus import audit


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def save(path, obj):
    path.write_text(json.dumps(obj), encoding="utf-8")


def write_rows(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows(rows)


@pytest.fixture
def corpus(tmp_path):
    raw = tmp_path / "raw"
    directory = tmp_path / "rankings"
    directory.mkdir()
    reviews = {}
    hashes = {}
    # 23 eligible families split into 13 development positions and 10 test.
    # The thirteenth development family loses eligibility after deduplication.
    dev = [8, 3, 11, 4, 6, 22, 13, 16, 0, 19, 7, 14, 15]
    for i in range(119):
        name = f"r{i:02}"
        key = 1 if i == 23 else i
        family = f"r{key:02}"
        folder = raw / name
        folder.mkdir(parents=True)
        n = 100 if i < 24 else 6
        labels = {f"W{i * 1000 + j + 1}": int(j < 4) for j in range(n)}
        if i == 23:
            # Same candidate as r01, different inclusion criterion.
            labels["W1001"] = labels.pop("W23100")
        if i == 0:
            labels["W15100"] = 0
        source = {"key": name, "publication": {"doi": "10.1/" + family},
                  "data": {"n_records": len(labels) + int(i == 3), "n_records_included": 4}}
        save(folder / "metadata.json", source)
        write_rows(folder / "labels.csv", [["openalex_id", "label_included"],
                                          *[["https://openalex.org/" + k.lower(), v] for k, v in labels.items()]])
        # Intentionally not a valid ZIP file. The audit must never unpack these bytes.
        (folder / "works_1.zip").write_bytes(b"opaque volume")
        if i < 2:
            (folder / "works_2.zip").write_bytes(b"second volume")
        entry = {"family": family, "status": "initial_exclusion", "total": len(labels), "included": 4,
                 "oa": len(labels), "oa_included": 4, "not_in_archive": 0,
                 "sha256": {p.name: digest(p) for p in folder.iterdir()}}
        reviews[name] = entry
        if i >= 24:
            continue
        group = "test"
        if key in dev:
            position = dev.index(key) % 12
            role = ("gate", "audit", "feedback")[position % 3]
            group = f"g{position // 3 + 1}-{role}"
        drop = ["W15100"] if i in (0, 15) else []
        for k in drop:
            labels.pop(k)
        entry.update(group=group, n=len(labels), positives=4, drop=drop,
                     status="after_dedup_exclusion" if i == 15 else "use")
        if i == 15:
            continue
        seed = min((k for k, y in labels.items() if y),
                   key=lambda k: sha256(f"vf-seed-v1|{name}|{k}".encode()).digest())
        order = [seed] + sorted(set(labels) - {seed})
        table = [["work", "label", "initial", "bm25", "seed", "lexical", "title", "positive", "contrast", "bayes"]]
        for k in sorted(labels):
            rank = order.index(k)
            table.append([k, labels[k], rank, rank, *([""] * 6 if rank < 10 else [500] * 6)])
        path = directory / f"{name}.csv"
        write_rows(path, table)
        hashes[name] = digest(path)
    save(tmp_path / "corpus.json", {"release": "d6c46f32bd0e325a64eafa9da6dd3bdb9db5579f", "reviews": reviews})
    save(tmp_path / "rankings.json", hashes)
    return tmp_path


def test_published_checks_and_optional_raw(corpus):
    report = audit(corpus)
    assert report["families"] == 118 and report["retained_families"] == 22
    assert len(report["groups"]) == 13 and report["groups"]["test"]["families"] == 10
    assert report["groups"]["test"]["reviews"] == 11
    assert report["dropped_rows"] == 2 and report["dropped_works"] == 1
    assert report["retained_works_with_both_labels"] == 1
    assert report["statuses"] == {"initial_exclusion": 95, "after_dedup_exclusion": 1, "use": 23}
    assert "source_check" not in report
    assert audit(corpus, raw=corpus / "raw")["source_check"] == {
        "files": 359, "metadata_total_disagreements": 1, "metadata_included_disagreements": 0}


@pytest.mark.parametrize("kind", ("hash", "header", "label", "seed", "rank", "prefix", "tail",
                                 "feature", "order", "cross_family", "dropped"))
def test_ranking_corruption_even_with_updated_digest(corpus, kind):
    table = corpus / "rankings/r00.csv"
    with table.open(encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    seed = next(r for r in rows if r[2] == "0")
    tail = sorted((r for r in rows[1:] if r[4]), key=lambda r: int(r[2]))
    if kind == "header":
        rows[0][1] = "unexpected"
    elif kind == "label":
        seed[1] = "2"
    elif kind == "seed":
        alternate = next(r for r in rows[1:] if r[2] == "1")
        seed[2:4], alternate[2:4] = alternate[2:4], seed[2:4]
    elif kind == "rank":
        tail[0][3] = tail[1][3]
    elif kind == "prefix":
        seed[5] = "0"
    elif kind == "tail":
        tail[1][7] = ""
    elif kind == "feature":
        tail[1][7] = "499"
    elif kind == "order":
        for pos, row in enumerate(tail):
            row[4] = str((1000 * pos + 44) // 89)
    elif kind in ("cross_family", "dropped"):
        tail[0][0] = "W2050" if kind == "cross_family" else "W15100"
        rows[1:] = sorted(rows[1:])
    if kind == "hash":
        table.write_bytes(table.read_bytes() + b"\n")
    else:
        write_rows(table, rows)
        manifest = corpus / "rankings.json"
        save(manifest, {**json.loads(manifest.read_bytes()), "r00": digest(table)})
    with pytest.raises(ValueError):
        audit(corpus)


@pytest.mark.parametrize("change", ({"group": "test"}, {"status": "initial_exclusion"},
                                    {"drop": ["W999"]}, {"oa": 102}, {"positives": 0}))
def test_split_and_exclusion_corruption(corpus, change):
    manifest = corpus / "corpus.json"
    x = json.loads(manifest.read_bytes())
    x["reviews"]["r00"].update(change)
    save(manifest, x)
    with pytest.raises(ValueError):
        audit(corpus)


def test_raw_digest_and_source_family_reconstruction(corpus):
    source = corpus / "raw/r23/metadata.json"
    meta = json.loads(source.read_bytes())
    meta["publication"]["doi"] = "10.1/changed"
    save(source, meta)
    with pytest.raises(ValueError, match="Raw SHA256"):
        audit(corpus, raw=corpus / "raw")
    path = corpus / "corpus.json"
    manifest = json.loads(path.read_bytes())
    manifest["reviews"]["r23"]["sha256"]["metadata.json"] = digest(source)
    save(path, manifest)
    with pytest.raises(ValueError, match="Source family"):
        audit(corpus, raw=corpus / "raw")


def test_source_labels_match_by_identifier_not_only_totals(corpus):
    source = corpus / "raw/r01/labels.csv"
    with source.open(encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    rows[1][1], rows[-1][1] = rows[-1][1], rows[1][1]
    write_rows(source, rows)
    path = corpus / "corpus.json"
    manifest = json.loads(path.read_bytes())
    manifest["reviews"]["r01"]["sha256"]["labels.csv"] = digest(source)
    save(path, manifest)
    with pytest.raises(ValueError, match="Published label mismatch"):
        audit(corpus, raw=corpus / "raw")
