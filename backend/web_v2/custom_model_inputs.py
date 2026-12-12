"""Validate dataset columns and splits using the caller's authorized table readers."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List

import pandas as pd
from fastapi import HTTPException


_STRUCTURE_MODELS = ("prosst", "protssn", "saprot")
_SES_STRUCTURE_COLUMNS = {"foldseek_seq", "ss8_seq"}


def is_ses_adapter(method: str) -> bool:
    m = str(method or "").strip().lower()
    return m in {"ses-adapter", "ses_adapter"}


def _is_structure_plm(plm_display: str, plm_model: str) -> bool:
    hint = f"{plm_display} {plm_model}".lower()
    return any(key in hint for key in _STRUCTURE_MODELS)


def _is_residue_level_problem(problem_type: str) -> bool:
    return str(problem_type or "").strip().lower().startswith("residue_")


def normalize_structure_seq_list(raw: Any) -> List[str]:
    if isinstance(raw, list):
        values = [str(x).strip() for x in raw]
    else:
        values = [x.strip() for x in str(raw or "").split(",")]
    return [x for x in values if x in _SES_STRUCTURE_COLUMNS]


@dataclass(frozen=True)
class DatasetInputs:
    read_columns: Callable[[str], List[str]]
    read_table: Callable[..., pd.DataFrame]
    resolve_file: Callable[[str], Path]

    def _dataset_columns(self, dataset_ref: str, split_hint: str = "train") -> List[str]:
        ref = str(dataset_ref or "").strip()
        if not ref:
            return []
        ref_path = Path(ref).expanduser()
        if ref_path.suffix.lower() in {".csv", ".tsv", ".xlsx", ".xls"}:
            return [str(x) for x in self.read_columns(ref)]
        from datasets import load_dataset
        dataset = load_dataset(ref)
        if isinstance(dataset, dict):
            if split_hint in dataset:
                split_data = dataset[split_hint]
            else:
                first_split = next(iter(dataset.keys()), None)
                if not first_split:
                    return []
                split_data = dataset[first_split]
        else:
            split_data = dataset
        columns = getattr(split_data, "column_names", None) or []
        return [str(x) for x in columns]

    def _check_adapter_source(
        self,
        *,
        structure_seq_list: List[str],
        pdb_dir: str,
        sources: List[Dict[str, str]],
        context: str,
    ) -> None:
        requested = [x for x in structure_seq_list if x in _SES_STRUCTURE_COLUMNS]
        if not requested:
            raise HTTPException(
                status_code=400,
                detail=f"{context}: ses-adapter requires structure_seq with foldseek_seq and/or ss8_seq.",
            )
        if pdb_dir:
            return
        missing_by_source: List[str] = []
        for src in sources:
            src_name = src.get("name", "dataset")
            src_type = src.get("type", "")
            src_value = str(src.get("value", "")).strip()
            if not src_value:
                continue
            try:
                if src_type == "file":
                    columns = set(str(x) for x in self.read_columns(src_value))
                else:
                    columns = set(self._dataset_columns(src_value, split_hint=src.get("split", "train")))
            except Exception as exc:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"{context}: unable to verify structure columns for {src_name}. "
                        f"Provide PDB Folder or a dataset with required columns. ({exc})"
                    ),
                ) from exc
            miss = [c for c in requested if c not in columns]
            if miss:
                missing_by_source.append(f"{src_name} missing {', '.join(miss)}")
        if missing_by_source:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"{context}: ses-adapter requires selected structure columns in dataset "
                    f"or a PDB Folder. " + "; ".join(missing_by_source)
                ),
            )

    def validate_structure_requirements(
        self,
        *,
        context: str,
        plm_display: str,
        plm_model: str,
        method: str,
        problem_type: str,
        structure_seq_list: List[str],
        pdb_dir: str,
        sources: List[Dict[str, str]],
    ) -> None:
        is_structure_model = _is_structure_plm(plm_display, plm_model)
        is_ses = is_ses_adapter(method)
        if is_structure_model and not pdb_dir:
            raise HTTPException(status_code=400, detail=f"{context}: PDB Folder is required for ProSST/ProtSSN/SaProt.")
        if context == "Training" and is_ses and _is_residue_level_problem(problem_type):
            raise HTTPException(status_code=400, detail=f"{context}: ses-adapter is not supported for residue-level training tasks.")
        if is_ses:
            self._check_adapter_source(
                structure_seq_list=structure_seq_list,
                pdb_dir=pdb_dir,
                sources=sources,
                context=context,
            )

    def uploaded_training_stats(self, args: Dict[str, Any]) -> Dict[str, int]:
        """Validate uploaded data before enqueueing and show the actual planned split sizes."""
        from mcp_tools.models.factory.training.data.split_policy import holdout_indices, assert_disjoint_sequences
        frames = {name: self.read_table(args[field], sample_n=None)
                  for name, field in (("train", "train_file"), ("validation", "valid_file"), ("test", "test_file"))
                  if args.get(field)}
        if "train" not in frames:
            raise HTTPException(400, "Upload a training table first.")
        seq, label = args.get("sequence_column_name", "aa_seq"), args.get("label_column_name", "label")
        try:
            for name, frame in frames.items():
                if frame.empty: raise ValueError(f"The {name} table is empty.")
                for column in (seq, label):
                    if column not in frame: raise ValueError(f"Column '{column}' is missing from the {name} table.")
                    if frame[column].isna().any(): raise ValueError(f"Column '{column}' has empty values in the {name} table.")
            missing = [name for name in ("validation", "test") if name not in frames]
            if missing:
                original = frames["train"]
                labels = original[label].tolist() if args.get("problem_type") == "single_label_classification" else None
                indices = holdout_indices(original[seq].tolist(), missing, labels)
                for name, rows in indices.items(): frames[name] = original.iloc[rows]
            assert_disjoint_sequences({name: frame[seq] for name, frame in frames.items()})
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        return {name: len(frame) for name, frame in frames.items()}

    def _row_count(self, path: str) -> int:
        if not path:
            return 0
        try:
            source = self.resolve_file(path)
        except HTTPException:
            return 0
        if not source.is_file():
            return 0
        try:
            if source.suffix.lower() in {".csv", ".tsv"}:
                with source.open("r", encoding="utf-8", errors="ignore") as handle:
                    return max(sum(1 for _ in handle) - 1, 0)
            if source.suffix.lower() in {".xlsx", ".xls"}:
                return len(pd.read_excel(source))
        except Exception:
            return 0
        return 0

    def preview_upload(self, fields: Dict[str, Any]) -> Dict[str, Any]:
        files = {
            split: str(fields.get(key) or "").strip()
            for split, key in (("train", "train_file"), ("validation", "valid_file"), ("test", "test_file"))
        }
        preview_path = next(path for path in files.values() if path)
        frame = self.read_table(preview_path, sample_n=3)
        columns = [str(column) for column in frame.columns]
        return {
            "dataset_name": preview_path,
            "stats": self.uploaded_training_stats(fields) if fields.get("training") else {
                split: self._row_count(path) for split, path in files.items()
            },
            "preview": {"columns": columns, "rows": [
                _preview_row(row.to_dict()) for _, row in frame.iterrows()
            ]},
            "column_options": columns,
        }


def _preview_row(row: Dict[str, Any]) -> Dict[str, str]:
    result: Dict[str, str] = {}
    for key, value in row.items():
        text = str(value)
        result[str(key)] = text[:120] + "..." if len(text) > 120 else text
    return result


def preview_dataset(name: str) -> Dict[str, Any]:
    """Load the optional dataset client only for a validated dataset reference."""
    from datasets import load_dataset

    dataset = load_dataset(name)
    split = "train" if "train" in dataset else next(iter(dataset))
    data = dataset[split]
    samples = data.select(range(min(3, len(data)))) if len(data) else []
    columns = list(samples[0].keys()) if len(samples) else []
    return {
        "dataset_name": name,
        "stats": {
            split: len(dataset[split]) if split in dataset else 0
            for split in ("train", "validation", "test")
        },
        "preview": {"columns": columns, "rows": [_preview_row(row) for row in samples]},
        "column_options": columns,
    }
