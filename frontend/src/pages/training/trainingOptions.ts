export const DEFAULT_METRICS = ["accuracy", "mcc", "f1", "precision", "recall", "auroc"];
const STRUCTURE_MODELS = ["protssn", "prosst", "saprot"];
const SES_STRUCTURE_COLUMNS = ["foldseek_seq", "ss8_seq"];

export const DEFAULT_OPTIONS = {
  problem_type: "single_label_classification",
  num_labels: 2,
  metrics: DEFAULT_METRICS,
  sequence_column_name: "aa_seq",
  label_column_name: "label",
  training_method: "full",
  pooling_method: "mean",
  batch_mode: "Batch Size Mode" as "Batch Size Mode" | "Batch Token Mode",
  batch_size: 8,
  batch_token: 4000,
  learning_rate: 0.0005,
  num_epochs: 20,
  max_seq_len: 1024,
  gradient_accumulation_steps: 1,
  warmup_steps: 0,
  scheduler: "linear",
  output_model_name: "best_model.pt",
  wandb_enabled: false,
  wandb_project: "",
  wandb_entity: "",
  patience: 10,
  num_workers: 4,
  max_grad_norm: -1,
  structure_seq: [] as string[],
  pdb_dir: "",
  lora_r: 8,
  lora_alpha: 32,
  lora_dropout: 0.1,
  lora_target_modules: "query,key,value",
  monitored_metrics: "accuracy",
  monitored_strategy: "max",
};

export type TrainingOptions = typeof DEFAULT_OPTIONS;

export function patchOptions(current: TrainingOptions, changes: Partial<TrainingOptions>) {
  return { ...current, ...changes };
}

export function taskDefaults(problem_type: string): Partial<TrainingOptions> {
  const regression = problem_type.includes("regression");
  return {
    problem_type,
    num_labels: regression ? 1 : 2,
    metrics: regression ? ["mse", "spearman_corr"] : DEFAULT_METRICS,
    monitored_metrics: regression ? "mse" : "accuracy",
    monitored_strategy: regression ? "min" : "max"
  };
}

export function datasetInputs(source: {
  datasetSelection: "Custom" | "Pre-defined";
  customDataSourceMode: "hf_local" | "upload";
  datasetConfig: string;
  datasetCustom: string;
  trainFile: string;
  validFile: string;
  testFile: string;
}) {
  const custom = source.datasetSelection === "Custom";
  const upload = custom && source.customDataSourceMode === "upload";
  return {
    dataset_selection: source.datasetSelection,
    dataset_config: source.datasetConfig,
    dataset_custom: custom && !upload ? source.datasetCustom : "",
    train_file: upload ? source.trainFile : "",
    valid_file: upload ? source.validFile : "",
    test_file: upload ? source.testFile : ""
  };
}

export function structureRequirements(model: string, options: TrainingOptions, columns: Set<string>, custom: boolean) {
  const isSesAdapter = ["ses-adapter", "ses_adapter"].includes(options.training_method.toLowerCase());
  const isStructurePlm = STRUCTURE_MODELS.some(key => model.toLowerCase().includes(key));
  const structureSeq = options.structure_seq.filter(item => SES_STRUCTURE_COLUMNS.includes(item));

  function issue() {
    if (isSesAdapter && options.problem_type.toLowerCase().startsWith("residue_")) return "errSesResidue" as const;
    if (isStructurePlm && !options.pdb_dir.trim()) return "errStructurePdb" as const;
    if (isSesAdapter && !structureSeq.length) return "errSesNeedsCols" as const;
    if (isSesAdapter && !options.pdb_dir.trim() && custom && structureSeq.some(col => !columns.has(col))) {
      return "errSesDatasetCols" as const;
    }
    return null;
  }
  return { isStructurePlm, showStructureSeq: isSesAdapter, showPdbDir: isSesAdapter || isStructurePlm, issue: issue() };
}

export function checkpointModel(allowed: Record<string, string>, path: string) {
  return Object.keys(allowed).find(name => allowed[name] === path) ?? "";
}
