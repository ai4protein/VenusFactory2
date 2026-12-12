"""Translate advanced sequence design fields into the runner's argument format."""

import argparse
import json
import os
import re
from pathlib import Path
from typing import Any

from fastapi import HTTPException


def proteinmpnn_default_namespace(**kwargs: Any) -> argparse.Namespace:
    defaults: dict[str, Any] = {
        "suppress_print": 1,
        "ca_only": False,
        "use_soluble_model": False,
        "path_to_model_weights": "",
        "model_name": "v_48_020",
        "seed": 0,
        "save_score": 0,
        "save_probs": 0,
        "score_only": 0,
        "path_to_fasta": "",
        "conditional_probs_only": 0,
        "conditional_probs_only_backbone": 0,
        "unconditional_probs_only": 0,
        "backbone_noise": 0.0,
        "num_seq_per_target": 8,
        "batch_size": 1,
        "max_length": 200000,
        "sampling_temp": "0.1",
        "out_folder": "",
        "pdb_path": "",
        "pdb_path_chains": "",
        "jsonl_path": "",
        "chain_id_jsonl": "",
        "fixed_positions_jsonl": "",
        "omit_AAs": "X",
        "bias_AA_jsonl": "",
        "bias_by_res_jsonl": "",
        "omit_AA_jsonl": "",
        "pssm_jsonl": "",
        "pssm_multi": 0.0,
        "pssm_threshold": 0.0,
        "pssm_log_odds_flag": 0,
        "pssm_bias_flag": 0,
        "tied_positions_jsonl": "",
    }
    defaults.update(kwargs)
    return argparse.Namespace(**defaults)


def proteinmpnn_latest_design_fasta(out_folder: Path, pdb_path: str) -> Path:
    pdb_name = Path(pdb_path).stem
    seqs_dir = out_folder / "seqs"
    matches = list(seqs_dir.glob(f"*_{pdb_name}.fasta"))
    if not matches:
        raise FileNotFoundError(f"ProteinMPNN output FASTA not found in {seqs_dir}")
    return max(matches, key=os.path.getmtime)


def write_jsonl_record(path: Path, value: dict[str, Any]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"{json.dumps(value, ensure_ascii=False)}\n", encoding="utf-8")
    return str(path)


def _raise_rule_error(field: str, message: str) -> None:
    raise HTTPException(status_code=400, detail=f"Invalid {field}: {message}")


def parse_fixed_residues_text(text: str) -> dict[str, list[int]]:
    raw = (text or "").strip()
    if not raw:
        return {}
    result: dict[str, set[int]] = {}

    def _add(chain: str, start: int, end: int) -> None:
        if start <= 0 or end <= 0:
            _raise_rule_error("fixed_residues_text", "residue index must be >= 1")
        if end < start:
            _raise_rule_error("fixed_residues_text", f"invalid range {start}-{end}")
        key = chain.strip().upper()
        if not re.fullmatch(r"[A-Z0-9]", key):
            _raise_rule_error("fixed_residues_text", f"invalid chain '{chain}'")
        bucket = result.setdefault(key, set())
        bucket.update(range(start, end + 1))

    if ":" in raw:
        groups = [g.strip() for g in raw.split(";") if g.strip()]
        for group in groups:
            if ":" not in group:
                _raise_rule_error("fixed_residues_text", f"expected chain group like A:12,13 in '{group}'")
            chain, positions_text = group.split(":", 1)
            if not positions_text.strip():
                _raise_rule_error("fixed_residues_text", f"missing residues for chain '{chain}'")
            for token in [t.strip() for t in positions_text.split(",") if t.strip()]:
                if "-" in token:
                    start_str, end_str = token.split("-", 1)
                    if not start_str.isdigit() or not end_str.isdigit():
                        _raise_rule_error("fixed_residues_text", f"invalid range '{token}'")
                    _add(chain, int(start_str), int(end_str))
                else:
                    if not token.isdigit():
                        _raise_rule_error("fixed_residues_text", f"invalid residue '{token}'")
                    idx = int(token)
                    _add(chain, idx, idx)
    else:
        tokens = [t.strip() for t in raw.split(",") if t.strip()]
        for token in tokens:
            m = re.fullmatch(r"([A-Za-z0-9])(\d+)(?:-(\d+))?", token)
            if not m:
                _raise_rule_error("fixed_residues_text", f"invalid token '{token}', use A12 or A12-15")
            chain = m.group(1)
            start = int(m.group(2))
            end = int(m.group(3) or start)
            _add(chain, start, end)

    return {chain: sorted(values) for chain, values in result.items()}


def parse_tied_positions_text(text: str) -> list[dict[str, list[int]]]:
    raw = (text or "").strip()
    if not raw:
        return []
    groups: list[dict[str, list[int]]] = []
    tokens = [t.strip() for t in raw.split(";") if t.strip()]
    for token in tokens:
        parts = [p.strip() for p in token.split("=") if p.strip()]
        if len(parts) < 2:
            _raise_rule_error("tied_positions_text", f"'{token}' must tie at least two positions, e.g. A12=B12")
        group: dict[str, list[int]] = {}
        for part in parts:
            m = re.fullmatch(r"([A-Za-z0-9])(\d+)", part)
            if not m:
                _raise_rule_error("tied_positions_text", f"invalid position '{part}'")
            chain = m.group(1).upper()
            idx = int(m.group(2))
            group[chain] = [idx]
        groups.append(group)
    return groups


def parse_aa_bias_text(text: str) -> dict[str, float]:
    raw = (text or "").strip()
    if not raw:
        return {}
    result: dict[str, float] = {}
    for token in [t.strip() for t in raw.split(",") if t.strip()]:
        if ":" not in token:
            _raise_rule_error("aa_bias_text", f"invalid token '{token}', use A:-1.1,F:0.7")
        aa, value = token.split(":", 1)
        aa = aa.strip().upper()
        if not re.fullmatch(r"[A-Z]", aa):
            _raise_rule_error("aa_bias_text", f"invalid amino acid '{aa}'")
        try:
            result[aa] = float(value.strip())
        except ValueError:
            _raise_rule_error("aa_bias_text", f"invalid bias value '{value}'")
    return result


def parse_optional_json_object(field: str, text: str) -> dict[str, Any]:
    raw = (text or "").strip()
    if not raw:
        return {}
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        _raise_rule_error(field, "must be valid JSON object text")
    if not isinstance(payload, dict):
        _raise_rule_error(field, "must be a JSON object")
    return payload


def build_homomer_tied_positions(pdb_path: str, chains: list[str]) -> list[dict[str, list[int]]]:
    from mcp_tools.models.pretrained.design.proteinmpnn.protein_mpnn_utils import parse_PDB

    chain_list = chains
    if not chain_list:
        pdb_dict_list = parse_PDB(pdb_path)
        chain_list = sorted([k[-1:] for k in pdb_dict_list[0] if k.startswith("seq_chain_")])
    if not chain_list:
        return []
    pdb_dict_list = parse_PDB(pdb_path, input_chain_list=chain_list)
    chain_length = len(pdb_dict_list[0][f"seq_chain_{chain_list[0]}"])
    return [{chain: [idx] for chain in chain_list} for idx in range(1, chain_length + 1)]
