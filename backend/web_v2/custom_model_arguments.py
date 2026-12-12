"""Build the same validated CLI arguments for previews and queued custom models."""

import math
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List

from fastapi import HTTPException

from backend.web_v2.custom_model_inputs import (
    DatasetInputs,
    is_ses_adapter,
    normalize_structure_seq_list,
)


def _normalized_output_model_name(raw_name: str) -> str:
    name = str(raw_name or "").strip()
    if not name:
        name = "best_model.pt"
    if not name.lower().endswith(".pt"):
        name = f"{name}.pt"
    return name


@dataclass(frozen=True)
class ModelArguments:
    """Keep path ownership and online policy checks with the API request."""

    datasets: DatasetInputs
    require_training_model: Callable[[Dict[str, Any]], None]
    check_dataset_id: Callable[[str], None]
    resolve_file: Callable[[str], Path]
    read_json: Callable[[Path], Dict[str, Any]]

    def training(self, payload: Dict[str, Any], constant: Dict[str, Any]) -> Dict[str, Any]:
        plm_models = constant.get("plm_models", {})
        dataset_configs = constant.get("dataset_configs", {})

        plm_display = payload.get("plm_model", "")
        if plm_display not in plm_models:
            raise HTTPException(status_code=400, detail=f"Unknown plm_model: {plm_display}")

        self.require_training_model({"plm_model": plm_models[plm_display]})
        self.check_dataset_id(str(payload.get("dataset_custom") or "").strip())
        dataset_selection = payload.get("dataset_selection", "Custom")
        output_dir = str(payload.get("output_dir", "demo"))
        if output_dir and not output_dir.startswith("ckpt") and not os.path.isabs(output_dir):
            output_dir = f"ckpt/{output_dir}"

        args: Dict[str, Any] = {
            "plm_model": plm_models[plm_display],
            "training_method": payload.get("training_method", "full"),
            "pooling_method": payload.get("pooling_method", "mean"),
            "learning_rate": payload.get("learning_rate", 5e-4),
            "num_epochs": payload.get("num_epochs", 20),
            "max_seq_len": payload.get("max_seq_len", 1024),
            "gradient_accumulation_steps": payload.get("gradient_accumulation_steps", 1),
            "warmup_steps": payload.get("warmup_steps", 0),
            "scheduler": payload.get("scheduler", "linear"),
            "output_model_name": _normalized_output_model_name(payload.get("output_model_name", "best_model.pt")),
            "output_dir": output_dir,
            "patience": payload.get("patience", 10),
            "num_workers": payload.get("num_workers", 4),
            "max_grad_norm": payload.get("max_grad_norm", -1),
            "monitor": payload.get("monitored_metrics", "accuracy"),
            "monitor_strategy": payload.get("monitored_strategy", "max"),
        }

        if dataset_selection == "Pre-defined":
            dataset_key = payload.get("dataset_config")
            if dataset_key not in dataset_configs:
                raise HTTPException(status_code=400, detail=f"Unknown dataset_config: {dataset_key}")
            cfg_path = dataset_configs[dataset_key]
            cfg = self.read_json(Path(cfg_path))
            args["dataset_config"] = cfg_path
            args["sequence_column_name"] = cfg.get("sequence_column_name", "aa_seq")
            args["label_column_name"] = cfg.get("label_column_name", "label")
        else:
            metrics = payload.get("metrics", [])
            if isinstance(metrics, list):
                metrics = ",".join(metrics)
            dataset_custom = str(payload.get("dataset_custom", "")).strip()
            train_file = str(payload.get("train_file", "")).strip()
            valid_file = str(payload.get("valid_file", "")).strip()
            test_file = str(payload.get("test_file", "")).strip()
            if train_file:
                train_file = str(self.resolve_file(train_file))
            if valid_file:
                valid_file = str(self.resolve_file(valid_file))
            if test_file:
                test_file = str(self.resolve_file(test_file))
            if (valid_file or test_file) and not train_file:
                raise HTTPException(400, "Add a training table before validation or test data.")
            if not dataset_custom and not train_file:
                raise HTTPException(400, "Upload a training table or choose a dataset.")
            supplied = [p for p in (train_file, valid_file, test_file) if p]
            if len(set(supplied)) != len(supplied):
                raise HTTPException(400, "Use different files for training, validation and test data.")
            effective_dataset = dataset_custom or train_file
            args.update(
                {
                    "dataset": effective_dataset,
                    "problem_type": payload.get("problem_type", "single_label_classification"),
                    "num_labels": payload.get("num_labels", 2),
                    "metrics": metrics or "accuracy,mcc,f1,precision,recall,auroc",
                    "sequence_column_name": payload.get("sequence_column_name", "aa_seq"),
                    "label_column_name": payload.get("label_column_name", "label"),
                }
            )
            if train_file:
                args["train_file"] = train_file
            if valid_file:
                args["valid_file"] = valid_file
            if test_file:
                args["test_file"] = test_file

        if args.get("train_file"):
            self.datasets.uploaded_training_stats(args)

        batch_mode = payload.get("batch_mode", "Batch Size Mode")
        if batch_mode == "Batch Size Mode":
            args["batch_size"] = payload.get("batch_size", 8)
        else:
            args["batch_token"] = payload.get("batch_token", 4000)

        if payload.get("wandb_enabled"):
            args["wandb"] = True
            if payload.get("wandb_project"):
                args["wandb_project"] = payload["wandb_project"]
            if payload.get("wandb_entity"):
                args["wandb_entity"] = payload["wandb_entity"]

        if payload.get("training_mode") == "Continue Training":
            checkpoint = str(payload.get("transfer_model_dropdown") or "").strip()
            if not checkpoint:
                raise HTTPException(400, "Select a checkpoint to continue training.")
            args["initial_model_path"] = str(self.resolve_file(checkpoint))
        self.require_training_model(args)
        # argparse rejects "2.0" for --num_epochs even when the JSON number
        # passed the integer check. Preview and execution share this conversion.
        for name in ("num_epochs", "max_seq_len", "gradient_accumulation_steps", "batch_size", "batch_token", "learning_rate"):
            if name not in args:
                continue
            raw = args[name]
            error = f"Enter a valid positive value for {name}."
            if isinstance(raw, bool):
                raise HTTPException(400, error)
            try:
                value = float(raw)
            except (TypeError, ValueError, OverflowError) as exc:
                raise HTTPException(400, error) from exc
            if not math.isfinite(value) or value <= 0 or (name != "learning_rate" and not value.is_integer()):
                raise HTTPException(400, error)
            args[name] = value if name == "learning_rate" else int(value)
        method = args.get("training_method")
        if method in ["plm-lora", "plm-qlora", "plm-adalora", "plm-dora", "plm-ia3"]:
            lora_modules = payload.get("lora_target_modules", "")
            if isinstance(lora_modules, str):
                lora_modules = [m.strip() for m in lora_modules.split(",") if m.strip()]
            args["lora_r"] = payload.get("lora_r", 8)
            args["lora_alpha"] = payload.get("lora_alpha", 32)
            args["lora_dropout"] = payload.get("lora_dropout", 0.1)
            args["lora_target_modules"] = lora_modules

        structure_seq = payload.get("structure_seq", [])
        structure_seq_list = normalize_structure_seq_list(structure_seq)
        if method == "ses-adapter" and structure_seq_list:
            args["structure_seq"] = ",".join(structure_seq_list)
        pdb_dir = str(payload.get("pdb_dir", "")).strip()
        if pdb_dir:
            args["pdb_dir"] = pdb_dir

        sources: List[Dict[str, str]] = []
        if dataset_selection == "Custom":
            if args.get("train_file"):
                sources.append({"name": "train_file", "type": "file", "value": str(args.get("train_file", ""))})
            if args.get("valid_file"):
                sources.append({"name": "valid_file", "type": "file", "value": str(args.get("valid_file", ""))})
            if args.get("test_file"):
                sources.append({"name": "test_file", "type": "file", "value": str(args.get("test_file", ""))})
            dataset_custom = str(args.get("dataset", "")).strip()
            if dataset_custom and not sources:
                sources.append({"name": "dataset_custom", "type": "dataset", "value": dataset_custom, "split": "train"})
        self.datasets.validate_structure_requirements(
            context="Training",
            plm_display=plm_display,
            plm_model=plm_models[plm_display],
            method=str(args.get("training_method", "")),
            problem_type=str(args.get("problem_type", "")),
            structure_seq_list=structure_seq_list,
            pdb_dir=pdb_dir,
            sources=sources,
        )

        return args

    def evaluation(self, payload: Dict[str, Any], constant: Dict[str, Any]) -> Dict[str, Any]:
        plm_models = constant.get("plm_models", {})
        dataset_configs = constant.get("dataset_configs", {})
        plm_display = payload.get("plm_model", "")
        if plm_display not in plm_models:
            raise HTTPException(status_code=400, detail=f"Unknown plm_model: {plm_display}")

        args: Dict[str, Any] = {
            "plm_model": plm_models[plm_display],
            "model_path": payload.get("model_path", ""),
            "eval_method": payload.get("eval_method", "full"),
            "pooling_method": payload.get("pooling_method", "mean"),
            "sequence_column_name": payload.get("sequence_column_name", "aa_seq"),
            "label_column_name": payload.get("label_column_name", "label"),
        }

        if payload.get("dataset_selection", "Custom") == "Custom":
            dataset_custom = str(payload.get("dataset_custom", "")).strip()
            test_file = str(payload.get("test_file", "")).strip()
            if test_file:
                test_file = str(self.resolve_file(test_file))
            effective_test_file = test_file or dataset_custom
            if not effective_test_file:
                raise HTTPException(status_code=400, detail="Custom evaluation requires test_file or dataset_custom")
            metrics = payload.get("metrics", [])
            if isinstance(metrics, list):
                metrics = ",".join(metrics)
            args.update(
                {
                    "dataset": dataset_custom or effective_test_file,
                    "test_file": effective_test_file,
                    "problem_type": payload.get("problem_type", "single_label_classification"),
                    "num_labels": payload.get("num_labels", 2),
                    "metrics": metrics or "accuracy,mcc,f1,precision,recall,auroc",
                }
            )
        else:
            dataset_key = payload.get("dataset_config")
            if dataset_key not in dataset_configs:
                raise HTTPException(status_code=400, detail=f"Unknown dataset_config: {dataset_key}")
            cfg = self.read_json(Path(dataset_configs[dataset_key]))
            dataset_name = str(cfg.get("dataset", "")).strip()
            test_file = str(cfg.get("test_file", "")).strip() or dataset_name
            if not test_file:
                raise HTTPException(status_code=400, detail=f"Dataset config {dataset_key} missing dataset/test_file")

            cfg_metrics = cfg.get("metrics", "")
            if isinstance(cfg_metrics, list):
                cfg_metrics = ",".join([str(x).strip() for x in cfg_metrics if str(x).strip()])

            args.update(
                {
                    "dataset": dataset_name or test_file,
                    "test_file": test_file,
                    "problem_type": cfg.get("problem_type", "single_label_classification"),
                    "num_labels": cfg.get("num_labels", 2),
                    "metrics": cfg_metrics or "accuracy,mcc,f1,precision,recall,auroc",
                    "sequence_column_name": cfg.get("sequence_column_name", args.get("sequence_column_name", "aa_seq")),
                    "label_column_name": cfg.get("label_column_name", args.get("label_column_name", "label")),
                    "split": cfg.get("split", payload.get("split", "")),
                }
            )

        if payload.get("batch_mode", "Batch Size Mode") == "Batch Size Mode":
            args["batch_size"] = payload.get("batch_size", 1)
        else:
            args["batch_token"] = payload.get("batch_token", 2000)

        structure_seq = payload.get("structure_seq", [])
        structure_seq_list = normalize_structure_seq_list(structure_seq)
        if args["eval_method"] == "ses-adapter" and structure_seq_list:
            args["structure_seq"] = ",".join(structure_seq_list)
            if "foldseek_seq" in structure_seq_list:
                args["use_foldseek"] = True
            if "ss8_seq" in structure_seq_list:
                args["use_ss8"] = True

        pdb_dir = str(payload.get("pdb_dir", "")).strip()
        if pdb_dir:
            args["pdb_dir"] = pdb_dir
        sources: List[Dict[str, str]] = []
        if payload.get("dataset_selection", "Custom") == "Custom":
            if args.get("test_file"):
                sources.append({"name": "test_file", "type": "file", "value": str(args.get("test_file", ""))})
            dataset_custom = str(payload.get("dataset_custom", "")).strip()
            if dataset_custom and not sources:
                sources.append({"name": "dataset_custom", "type": "dataset", "value": dataset_custom, "split": "test"})
        self.datasets.validate_structure_requirements(
            context="Evaluation",
            plm_display=plm_display,
            plm_model=plm_models[plm_display],
            method=str(args.get("eval_method", "")),
            problem_type=str(args.get("problem_type", "")),
            structure_seq_list=structure_seq_list,
            pdb_dir=pdb_dir,
            sources=sources,
        )
        return args

    def predict(self, payload: Dict[str, Any], constant: Dict[str, Any]) -> Dict[str, Any]:
        plm_models = constant.get("plm_models", {})
        plm_display = payload.get("plm_model", "")
        if plm_display not in plm_models:
            raise HTTPException(status_code=400, detail=f"Unknown plm_model: {plm_display}")

        args: Dict[str, Any] = {
            "plm_model": plm_models[plm_display],
            "model_path": payload.get("model_path", ""),
            "eval_method": payload.get("eval_method", "full"),
            "pooling_method": payload.get("pooling_method", "mean"),
            "problem_type": payload.get("problem_type", "single_label_classification"),
            "num_labels": payload.get("num_labels", 2),
        }

        if payload.get("prediction_mode", "single") == "single":
            args["aa_seq"] = payload.get("aa_seq", "")
        else:
            input_file = str(payload.get("input_file", "")).strip()
            args["input_file"] = str(self.resolve_file(input_file)) if input_file else ""
            if payload.get("batch_size") is not None:
                args["batch_size"] = payload.get("batch_size")

        structure_seq = payload.get("structure_seq", [])
        structure_seq_list = normalize_structure_seq_list(structure_seq)
        if args["eval_method"] == "ses-adapter" and structure_seq_list:
            args["structure_seq"] = ",".join(structure_seq_list)
            if "foldseek_seq" in structure_seq_list:
                args["use_foldseek"] = True
            if "ss8_seq" in structure_seq_list:
                args["use_ss8"] = True

        if payload.get("foldseek_seq"):
            args["foldseek_seq"] = payload["foldseek_seq"]
        if payload.get("ss8_seq"):
            args["ss8_seq"] = payload["ss8_seq"]
        pdb_dir = str(payload.get("pdb_dir", "")).strip()
        if pdb_dir:
            args["pdb_dir"] = pdb_dir

        sources: List[Dict[str, str]] = []
        prediction_mode = str(payload.get("prediction_mode", "single"))
        if prediction_mode == "batch":
            input_file = str(args.get("input_file", "")).strip()
            if input_file:
                sources.append({"name": "input_file", "type": "file", "value": input_file})
        self.datasets.validate_structure_requirements(
            context="Predict",
            plm_display=plm_display,
            plm_model=plm_models[plm_display],
            method=str(args.get("eval_method", "")),
            problem_type=str(args.get("problem_type", "")),
            structure_seq_list=structure_seq_list,
            pdb_dir=pdb_dir,
            sources=sources,
        )
        if is_ses_adapter(str(args.get("eval_method", ""))) and prediction_mode == "single":
            if "foldseek_seq" in structure_seq_list and not str(args.get("foldseek_seq", "")).strip() and not pdb_dir:
                raise HTTPException(status_code=400, detail="Predict: single mode ses-adapter with foldseek_seq requires Foldseek Sequence or PDB Folder.")
            if "ss8_seq" in structure_seq_list and not str(args.get("ss8_seq", "")).strip() and not pdb_dir:
                raise HTTPException(status_code=400, detail="Predict: single mode ses-adapter with ss8_seq requires SS8 Sequence or PDB Folder.")

        return args


def build_exec_cmd(script: str, args: Dict[str, Any]) -> List[str]:
    # Use unbuffered Python output so SSE can stream epoch logs immediately.
    cmd = [sys.executable, "-u", script]
    for key, value in args.items():
        if value is None or value == "":
            continue
        if isinstance(value, bool):
            if value:
                cmd.append(f"--{key}")
        elif isinstance(value, list):
            if value:
                cmd.append(f"--{key}")
                cmd.extend([str(v) for v in value])
        else:
            cmd.extend([f"--{key}", str(value)])
    return cmd
