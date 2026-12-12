"""Parse sequence previews and format advanced model result tables and SSE envelopes."""

import re
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

from backend.web_v2.sse_events import encode_event as _sse


def count_fasta_records(normalized_fasta: str) -> int:
    return sum(1 for line in normalized_fasta.splitlines() if line.startswith(">"))


def parse_normalized_fasta_records(normalized_fasta: str) -> list[tuple[str, str]]:
    records: list[tuple[str, str]] = []
    current_header = ""
    current_seq_parts: list[str] = []
    for line in normalized_fasta.splitlines():
        if line.startswith(">"):
            if current_header and current_seq_parts:
                records.append((current_header, "".join(current_seq_parts)))
            current_header = line[1:].strip() or "sequence"
            current_seq_parts = []
            continue
        if line:
            current_seq_parts.append(line.strip())
    if current_header and current_seq_parts:
        records.append((current_header, "".join(current_seq_parts)))
    return records


def stream_success(payload: Dict[str, Any], final_message: str) -> list[str]:
    return [
        _sse("progress", {"progress": 0.98, "message": "Finalizing output artifacts..."}),
        _sse(
            "done",
            {
                "success": True,
                "final_progress": 1.0,
                "message": final_message,
                "result_payload": payload,
            },
        ),
    ]


def stream_error(message: str, status_code: int = 400) -> list[str]:
    return [
        _sse("error", {"message": message, "status_code": status_code}),
        _sse(
            "done",
            {
                "success": False,
                "final_progress": 0.0,
                "message": message,
            },
        ),
    ]


def extract_update_value(obj: Any) -> str:
    if isinstance(obj, dict):
        value = obj.get("value")
        return str(value) if value else ""
    return ""


def serialize_df(df: Any) -> List[Dict[str, Any]]:
    if isinstance(df, pd.DataFrame):
        if df.empty:
            return []
        return df.fillna("").to_dict(orient="records")
    return []


def run_generator_collect_last(gen: Any) -> Any:
    last = None
    for item in gen:
        last = item
    return last


def merge_sequence_row(
    row: dict[str, Any],
    sequence_index: int,
    sequence_header: str,
) -> dict[str, Any]:
    merged: dict[str, Any] = {"sequence_index": sequence_index, **row}
    canonical = (
        str(merged.get("Protein Name", "") or "").strip()
        or str(merged.get("protein_name", "") or "").strip()
        or str(merged.get("header", "") or "").strip()
        or str(merged.get("sequence_header", "") or "").strip()
        or sequence_header.strip()
    )

    # Use a single canonical naming column in merged table output.
    merged["Protein Name"] = canonical
    merged.pop("protein_name", None)
    merged.pop("header", None)
    merged.pop("sequence_header", None)

    return merged


def parse_fasta_preview_rows(fasta_path: Path, max_records: int = 200) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not fasta_path.exists() or not fasta_path.is_file():
        return rows
    header = ""
    seq_parts: list[str] = []

    def _flush() -> None:
        nonlocal header, seq_parts
        if not header:
            return
        sequence = "".join(seq_parts)
        score = ""
        global_score = ""
        header_text = header[1:] if header.startswith(">") else header
        m_score = re.search(r"score=([\-0-9.]+)", header_text)
        m_global = re.search(r"global_score=([\-0-9.]+)", header_text)
        if m_score:
            score = m_score.group(1)
        if m_global:
            global_score = m_global.group(1)
        rows.append(
            {
                "header": header_text,
                "sequence": sequence,
                "length": len(sequence),
                "score": score,
                "global_score": global_score,
            }
        )
        header = ""
        seq_parts = []

    with open(fasta_path, "r", encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line:
                continue
            if line.startswith(">"):
                _flush()
                header = line
                if len(rows) >= max_records:
                    break
            else:
                seq_parts.append(line)
        if len(rows) < max_records:
            _flush()
    return rows
