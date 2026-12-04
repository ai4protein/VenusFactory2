import json

import pytest

from backend.web_v2.research_report import compact_entry
from backend.web_v2.researcher import source_review
from backend.web_v2.researcher.source_validation import validate_assessments


def review(entry, claim, *, wrapped=True, url="https://www.uniprot.org/uniprotkb/P01542",
           choose_length=True):
    record = compact_entry(entry)
    source = {"id": "S2", "url": url, "kind": "database", "title": "UniProt",
              "evidence_level": "reference_protein_annotation" if wrapped else "database_annotation",
              "text": json.dumps({"entry": record} if wrapped else record)}
    document = {"id": "reference", "title": "Reference sequence", "text": claim + " [S2]"}
    units = source_review.units(document, [source])
    packet = source_review.packet(units, [source])
    passages = packet["sources"][0]["passages"]
    prefix = "/entry" if wrapped else ""
    pointers = {p["location"]["json_pointer"]: p["ref"] for p in passages}
    chosen = pointers.get(prefix + "/sequence" if choose_length else prefix + "/primaryAccession")
    row = {"unit_id": units[0]["id"], "classification": "factual", "verdict": "supported",
           "issues": [], "evidence": [chosen] if chosen else []}
    return validate_assessments(json.dumps({"assessments": [row]}), packet, [source])


def entry():
    return {"primaryAccession": "P01542", "sequence": {"length": 46, "value": "A" * 46},
            "comments": [{"text": "Long reference annotation " * 100}]}


@pytest.mark.parametrize("wrapped", [True, False])
def test_reference_length_is_cited_for_the_reference_accession(wrapped):
    snapshot = compact_entry(entry())
    assert snapshot["sequence"] == {"length": 46}
    checked = review(entry(), "The reference sequence length of UniProt P01542 is 46 residues.",
                     wrapped=wrapped)
    assert checked[0]["passed"]


@pytest.mark.parametrize("claim,options", [
    ("UniProt P01542 has a reference sequence length of 45 residues.", {}),
    ("UniProt P01542-2 has a reference sequence length of 46 residues.", {}),
    ("The observed chain length of 1CRN is 46 residues.", {}),
    ("UniProt P01542 has a sequence length of 46 residues. This proves thermostability.", {}),
    ("UniProt P01542 has a reference sequence length of 46 residues.", {"choose_length": False}),
    ("UniProt P01542 has a reference sequence length of 46 residues.",
     {"url": "https://example.org/uniprotkb/P01542"}),
])
def test_other_accessions_claims_and_passages_do_not_supply_reference_length(claim, options):
    with pytest.raises(ValueError):
        review(entry(), claim, **options)


@pytest.mark.parametrize("sequence", [None, {"value": "AAAA"}, {"length": True},
                                     {"length": 0}, {"length": 5, "value": "AAAA"}])
def test_missing_or_contradictory_lengths_are_not_added(sequence):
    assert "sequence" not in compact_entry({"primaryAccession": "P01542", "sequence": sequence})

def test_source_url_and_saved_accession_must_agree():
    value = {**entry(), "primaryAccession": "P01542-2"}
    with pytest.raises(ValueError):
        review(value, "The reference sequence length of UniProt P01542 is 46 residues.")
