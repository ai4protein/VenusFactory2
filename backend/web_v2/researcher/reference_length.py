"""Verify an atomic UniProt reference-length claim against its cited source field."""
import json
import re

_ACCESSION = r"(?P<accession>[A-Z0-9]+(?:-[0-9]+)?)"
_LENGTH = r"(?P<length>[0-9]+) (?:residues?|aa|amino acids?)"
_PATTERNS = tuple(re.compile(pattern, re.I | re.ASCII) for pattern in (
    rf"(?:the )?(?:reference )?sequence length of UniProt(?:KB)? (?:accession )?{_ACCESSION} is {_LENGTH}",
    rf"UniProt(?:KB)? (?:accession )?{_ACCESSION} has a (?:reference )?sequence length of {_LENGTH}",
))


def uniprot_length_anchored(text, evidence, sources):
    statement = re.sub(r"(?:\s*\[S\d+\])+\s*\.?$", "", text.strip().rstrip(".")).strip().rstrip(".")
    for pattern in _PATTERNS:
        match = pattern.fullmatch(statement)
        if match:
            break
    else:
        return None
    accession, number = match["accession"].upper(), match["length"].lstrip("0")
    if not number:
        return False
    expected = "https://www.uniprot.org/uniprotkb/" + accession
    for item in evidence:
        source = sources.get(item["source_id"], {})
        if source.get("kind") != "database" or source.get("url") != expected:
            continue
        try:
            original = json.loads(source["text"])
            quote = json.loads(item["quote"])
        except (TypeError, ValueError, RecursionError):
            continue
        if not isinstance(original, dict) or not isinstance(quote, dict):
            continue
        wrapped = isinstance(original.get("entry"), dict)
        prefix = "/entry" if wrapped else ""
        record = original["entry"] if wrapped else original
        if record.get("primaryAccession") != accession or not isinstance(record.get("sequence"), dict):
            continue
        declared = record["sequence"].get("length")
        if type(declared) is not int or str(declared) != number:
            continue
        pointer = item["location"].get("json_pointer")
        if wrapped and pointer == "":
            quote = quote.get("entry")
        if pointer in {"", prefix} and isinstance(quote, dict) and quote.get("primaryAccession") == accession:
            quote = quote.get("sequence")
        elif pointer not in {prefix + "/sequence", prefix + "/sequence/length"}:
            continue
        if isinstance(quote, dict) and type(quote.get("length")) is int and quote["length"] == declared:
            return True
    return False
