import json

import pytest

from backend.web_v2.researcher.measurements import measured_values_anchored, measurements


def evidence(*records):
    return [{"quote": json.dumps(record)} for record in records]


RCSB = {"source": "pdb", "pdb_id": "1CRN", "structure_chain": "A", "entity_length": 48,
        "length": 46, "resolution_angstrom": [1.5]}
UNIPROT = {"database": "PDB", "id": "1CBN", "properties": [
    {"key": "Method", "value": "X-ray"}, {"key": "Resolution", "value": "0.83 A"},
    {"key": "Chains", "value": "A=1-46"}]}


@pytest.mark.parametrize("claim", ["The resolution of PDB 1CRN is 1.50 Å [S1].",
    "1CRN has a resolution of 0.15 nm.", "Resolution: 1.5 A.", "1CBN reports a resolution of 0.83 Å.",
    "The observed chain length of 1CRN is 46 residues.", "Entity length of 1CRN: 48 aa."])
def test_typed_structural_reading(claim):
    cited = evidence(RCSB) if "1CBN" not in claim else evidence(UNIPROT)
    assert measured_values_anchored(claim, cited)


@pytest.mark.parametrize("claim", ["The resolution of 1CRN is 0.83 Å.", "The resolution is 0.83 Å.",
    "The resolution of 1CBN is 0.84 Å.", "The resolution of 1CBN is 0.83 nm.",
    "The observed length of 1CRN is 48 residues.", "Entity length of 1CRN is 46 residues.",
    "The resolution of PDB 2XYZ is 1.5 Å.",
    "1CRN has a resolution of 1.5 Å. It is the highest-resolution protein structure available.",
    "The structure has 6 residues.", "The protein has 6.5% aromatic residues."])
def test_measurements_cannot_cross_entries_or_substantiate_an_unverified_claim(claim):
    assert not measured_values_anchored(claim, evidence(RCSB, UNIPROT))


@pytest.mark.parametrize("record", [
    {"source": "other", "pdb_id": "1CRN", "resolution_angstrom": [1.5]},
    {"source": "pdb", "pdb_id": "1CRN", "resolution_angstrom": ["1.5"]},
    {"source": "pdb", "pdb_id": "1CRN", "resolution_angstrom": [1.5, 2.0]},
    {"database": "PDB", "id": "1CRN", "properties": [{"key": "Chains", "value": "1.5 A"}]},
    {"database": "PDB", "id": "1CRN", "properties": [{"key": "Resolution"}, {"value": "1.5 A"}]},
])
def test_only_native_fields_with_unambiguous_dimensions_count(record):
    assert not measured_values_anchored("The resolution is 1.5 Å.", evidence(record))


def test_residue_count_is_distinct_from_a_position_or_pdb_id():
    assert measurements("The 46-residue structure of 1CRN spans residues 1–46.") == measurements("46 residues")
    assert not measurements("Cys3–Cys40 and 1CRN A residues 7–17.")


@pytest.mark.parametrize("claim", ["The resolution of 2XYZ is 1.5 A.",
    "The resolution of 1CRN is 9.5 A.", "The resolution of 1CRN is 9.5 Å."])
def test_named_ascii_reading_never_passes_on_an_empty_or_unrelated_value(claim):
    assert measurements(claim)
    assert not measured_values_anchored(claim, evidence(RCSB))


def test_prose_can_establish_a_reading_for_its_actual_entry():
    quote = [{"quote": "PDB 1CRN has a resolution of 1.5 Å."}]
    assert measured_values_anchored("The resolution of 1CRN is 1.50 A.", quote)
    assert measured_values_anchored("The resolution is 1.5 A.", quote)
    assert not measured_values_anchored("The resolution of 2XYZ is 1.5 A.", quote)
    assert not measured_values_anchored("The resolution of 1CRN is 9.5 A.", quote)
    assert not measured_values_anchored("The resolution of 2XYZ is 1.5 A.", [{"quote": "Resolution: 1.5 Å."}])


@pytest.mark.parametrize("other", ["1.7", "1.7 Å", None, False, -1, float("nan")])
def test_malformed_member_invalidates_an_otherwise_matching_reading(other):
    damaged = dict(RCSB, resolution_angstrom=[1.5, other])
    assert not measured_values_anchored("The resolution of 1CRN is 1.5 A.", evidence(damaged))
    assert not measured_values_anchored("The resolution is 1.5 Å.", evidence(damaged))


def test_named_prose_readings_are_bound_across_complete_sentences():
    quote = [{"quote": "The diffraction experiment is reported. PDB ID 1CRN has a resolution of 1.5 A."}]
    assert measured_values_anchored("The resolution of PDB ID: 1CRN is 1.5 A.", quote)
    assert not measured_values_anchored("The resolution of 2XYZ is 1.5 A. Other methods were discussed.", quote)


def test_extended_pdb_id_is_checked_in_full_against_the_resolver():
    from mcp_tools.tools.database.rcsb.research_target import pdb_identifier

    extended = "pdb_00001crn"
    record = dict(RCSB, pdb_id=pdb_identifier(extended))
    assert measured_values_anchored(f"The resolution of {extended.upper()} is 1.5 A.", evidence(record))
    assert not measured_values_anchored("The resolution of 1CRN is 1.5 A.", evidence(record))
    assert not measured_values_anchored(f"The resolution of {extended} is 1.5 A.", evidence(RCSB))
    for invalid in ("0CRN", "pdb_001crn"):
        with pytest.raises(ValueError):
            pdb_identifier(invalid)
        assert not measured_values_anchored(
            f"The resolution of {invalid} is 1.5 A.", [{"quote": "Resolution: 1.5 A."}])
