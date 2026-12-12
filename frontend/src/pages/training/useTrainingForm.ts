import { useSearchParams } from "react-router-dom";
import { initialProteinModel } from "../../lib/modelPlazaNavigation";
import { useEffect, useMemo, useReducer, useRef, useState } from "react";
import {
  fetchCustomModelMeta,
  fetchDatasetConfigDefaults,
  fetchModelConfig,
  fetchModelFolders,
  fetchModelsInFolder,
  previewDataset,
  uploadCustomModelDatasetFile,
  type CustomModelMeta,
  type DatasetConfigDefaults,
  type DatasetPreviewResult,
  type ModelOption
} from "../../lib/customModelApi";
import { useTrainingCopy } from "./trainingMessages";
import { DEFAULT_OPTIONS, checkpointModel, datasetInputs, patchOptions, structureRequirements } from "./trainingOptions";

type DatasetSplit = "train" | "valid" | "test";

export type TrainingForm = ReturnType<typeof useTrainingForm>;

export function useTrainingForm(readonly: boolean) {
  const { lang, t } = useTrainingCopy();
  const [searchParams] = useSearchParams();
  const requestedModel = searchParams.get("plm");
  const [meta, setMeta] = useState<CustomModelMeta | null>(null);
  const datasetRevision = useRef(0);
  const [rejectedFiles, setRejectedFiles] = useState<Partial<Record<DatasetSplit, string>>>({});
  const [uploadingFiles, setUploadingFiles] = useState(0);
  const [trainingMode, setTrainingMode] = useState<"From Scratch" | "Continue Training">("From Scratch");
  const [datasetSelection, setDatasetSelection] = useState<"Custom" | "Pre-defined">("Custom");
  const [customDataSourceMode, setCustomDataSourceMode] = useState<"hf_local" | "upload">("upload");
  const [datasetConfig, setDatasetConfig] = useState("");
  const [datasetCustom, setDatasetCustom] = useState("");
  const [trainFile, setTrainFile] = useState("");
  const [validFile, setValidFile] = useState("");
  const [testFile, setTestFile] = useState("");
  const [columnOptions, setColumnOptions] = useState<string[]>([]);
  const [plmModel, setPlmModel] = useState("");
  const [outputDir, setOutputDir] = useState("demo");
  const [folderOptions, setFolderOptions] = useState<string[]>([]);
  const [selectedFolder, setSelectedFolder] = useState("ckpt");
  const [modelOptions, setModelOptions] = useState<ModelOption[]>([]);
  const [selectedModelPath, setSelectedModelPath] = useState("");

  const [datasetPreview, setDatasetPreview] = useState<DatasetPreviewResult | null>(null);
  const [commandPreview, setCommandPreview] = useState("");
  const [error, setError] = useState("");
  const [datasetDefaults, setDatasetDefaults] = useState<DatasetConfigDefaults | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const emptySelectLabel = !meta ? t.loading : t.noOptions;
  const [options, setOptions] = useReducer(patchOptions, DEFAULT_OPTIONS);
  const { sequence_column_name: sequenceColumn, label_column_name: labelColumn, problem_type: problemType } = options;

  useEffect(() => {
    if (readonly) return;
    let cancelled = false;
    void (async () => {
      try {
        const data = await fetchCustomModelMeta();
        if (cancelled) return;
        setMeta(data);
        const firstPlm = initialProteinModel(requestedModel, data.training_plm_models || data.plm_models);
        const firstDataset = Object.keys(data.dataset_configs)[0] || "";
        setPlmModel(firstPlm);
        setDatasetConfig(firstDataset);
      } catch (err) {
        if (cancelled) return;
        setError(err instanceof Error ? err.message : t.failedLoadMeta);
      }
    })();
    return () => { cancelled = true; };
  }, [readonly, requestedModel]);

  useEffect(() => {
    if (readonly) return;
    if (trainingMode !== "Continue Training") return;
    let cancelled = false;
    void (async () => {
      try {
        const folders = await fetchModelFolders("ckpt");
        if (cancelled) return;
        setFolderOptions(folders.folders.length ? folders.folders : ["ckpt"]);
      } catch {
        if (cancelled) return;
        setFolderOptions(["ckpt"]);
      }
    })();
    return () => { cancelled = true; };
  }, [trainingMode, readonly]);

  useEffect(() => {
    if (readonly) return;
    if (trainingMode !== "Continue Training" || !selectedFolder) return;
    setModelOptions([]);
    setSelectedModelPath("");
    let cancelled = false;
    void (async () => {
      try {
        const models = await fetchModelsInFolder(selectedFolder);
        if (cancelled) return;
        setModelOptions(models.models);
        setSelectedModelPath(models.models[0]?.path || "");
      } catch {
        if (cancelled) return;
        setModelOptions([]);
        setSelectedModelPath("");
      }
    })();
    return () => { cancelled = true; };
  }, [trainingMode, selectedFolder, readonly]);

  useEffect(() => {
    if (readonly) return;
    if (!selectedModelPath || trainingMode !== "Continue Training" || !meta) return;
    let cancelled = false;
    void (async () => {
      try {
        const cfg = (await fetchModelConfig(selectedModelPath)).config;
        if (cancelled) return;
        if (typeof cfg.plm_model === "string") {
          const display = checkpointModel(meta.training_plm_models || meta.plm_models, cfg.plm_model);
          setPlmModel(display);
          if (!display) setError(lang === "zh" ? "此检查点的基础模型不适用于当前训练环境。" : "This checkpoint uses a protein model unavailable for training here.");
        }
        if (typeof cfg.training_method === "string") setOptions({ training_method: cfg.training_method });
        if (typeof cfg.pooling_method === "string") setOptions({ pooling_method: cfg.pooling_method });
        if (typeof cfg.problem_type === "string") setOptions({ problem_type: cfg.problem_type });
        if (typeof cfg.num_labels === "number") setOptions({ num_labels: cfg.num_labels });
      } catch {
        // ignore optional config mismatch
      }
    })();
    return () => { cancelled = true; };
  }, [selectedModelPath, meta, trainingMode, readonly]);

  useEffect(() => {
    if (readonly) return;
    if (datasetSelection !== "Pre-defined" || !datasetConfig) {
      setDatasetDefaults(null);
      return;
    }
    let cancelled = false;
    void (async () => {
      try {
        const cfg = await fetchDatasetConfigDefaults(datasetConfig);
        if (cancelled) return;
        setDatasetDefaults(cfg);
        if (typeof cfg.problem_type === "string") setOptions({ problem_type: cfg.problem_type });
        if (typeof cfg.num_labels === "number") setOptions({ num_labels: cfg.num_labels });
        if (Array.isArray(cfg.metrics) && cfg.metrics.length > 0) setOptions({ metrics: cfg.metrics });
        if (typeof cfg.sequence_column_name === "string") setOptions({ sequence_column_name: cfg.sequence_column_name });
        if (typeof cfg.label_column_name === "string") setOptions({ label_column_name: cfg.label_column_name });
        if (Array.isArray(cfg.structure_seq)) setOptions({ structure_seq: cfg.structure_seq });
        if (typeof cfg.pdb_dir === "string") setOptions({ pdb_dir: cfg.pdb_dir });
      } catch {
        if (!cancelled) setDatasetDefaults(null);
      }
    })();
    return () => { cancelled = true; };
  }, [datasetSelection, datasetConfig, readonly]);

  const selectableColumns = useMemo(() => {
    const merged = new Set<string>([...columnOptions, sequenceColumn, labelColumn]);
    return Array.from(merged).filter(Boolean);
  }, [columnOptions, sequenceColumn, labelColumn]);
  const plmModelKeys = useMemo(() => Object.keys(meta?.plm_models || {}), [meta?.plm_models, meta?.training_plm_models]);
  const datasetConfigKeys = useMemo(() => Object.keys(meta?.dataset_configs || {}), [meta?.dataset_configs]);
  const knownColumns = useMemo(() => {
    const previewCols = datasetPreview?.preview?.columns || [];
    return new Set<string>([...columnOptions, ...previewCols].map((x) => String(x || "").trim()).filter(Boolean));
  }, [columnOptions, datasetPreview]);
  const checkpoint = trainingMode === "Continue Training" ? selectedModelPath : "";
  const requirements = structureRequirements(
    [plmModel, checkpoint].join(" "), options, knownColumns, datasetSelection === "Custom"
  );
  const trainingRuleError = requirements.issue ? t[requirements.issue] : "";
  const inputs = datasetInputs({
    datasetSelection, customDataSourceMode, datasetConfig, datasetCustom, trainFile, validFile, testFile
  });
  useEffect(() => {
    datasetRevision.current += 1;
    setDatasetPreview(null); setCommandPreview("");
  }, [datasetSelection, datasetConfig, customDataSourceMode, datasetCustom, trainFile, validFile, testFile, sequenceColumn, labelColumn, problemType]);
  useEffect(() => { setColumnOptions([]); }, [datasetSelection, datasetConfig, customDataSourceMode, datasetCustom]);
  const dataReady = datasetSelection === "Pre-defined" ? Boolean(datasetConfig)
    : customDataSourceMode === "upload" ? Boolean(trainFile) && !Object.keys(rejectedFiles).length
    : Boolean(datasetCustom.trim());
  const formReady = dataReady && Boolean(plmModel) && (trainingMode !== "Continue Training" || Boolean(selectedModelPath)) && !trainingRuleError && !uploadingFiles;

  function selectSplit(kind: DatasetSplit, path: string) {
    const setFile = { train: setTrainFile, valid: setValidFile, test: setTestFile }[kind];
    setFile(path);
    if (kind === "train") setColumnOptions([]);
    setRejectedFiles(previous => {
      if (!(kind in previous)) return previous;
      const next = { ...previous };
      delete next[kind];
      return next;
    });
    setError("");
  }

  async function onUploadDatasetFile(file: File | null, kind: DatasetSplit) {
    if (!file) return;
    setUploadingFiles(n => n + 1);
    selectSplit(kind, "");
    try {
      const result = await uploadCustomModelDatasetFile(file);
      selectSplit(kind, result.file_path);
      if (kind === "train" && Array.isArray(result.columns)) {
        setColumnOptions(() => {
          const merged = new Set<string>(result.columns);
          return Array.from(merged).filter(Boolean);
        });
        if (result.columns.includes("aa_seq")) setOptions({ sequence_column_name: "aa_seq" });
        if (result.columns.includes("label")) setOptions({ label_column_name: "label" });
      }
    } catch (err) {
      setRejectedFiles(previous => ({ ...previous, [kind]: file.name }));
      setError(err instanceof Error ? err.message : t.errFileUploadFailed);
    } finally { setUploadingFiles(n => n - 1); }
  }

  async function onUseDatasetExample(kind: DatasetSplit) {
    if (readonly) return;
    const aminoAcids = "ACDEFGHIKLMNPQRSTVWY";
    const marker = kind === "train" ? "AA" : kind === "valid" ? "CC" : "DD";
    const rows = Array.from({ length: 40 }, (_, i) => `MKTAYIAKQRQISFVKSHFSRQ${marker}${aminoAcids[i % 20]}${i < 20 ? "A" : "C"},${i % 2}`);
    const content = "aa_seq,label\n" + rows.join("\n") + "\n";
    const file = new File([content], `${kind}_example.csv`, { type: "text/csv" });
    await onUploadDatasetFile(file, kind);
  }

  async function onPreviewDataset() {
    setError("");
    setPreviewLoading(true);
    const revision = datasetRevision.current;
    try {
      const result = await previewDataset({
        ...inputs,
        training: true,
        sequence_column_name: sequenceColumn,
        label_column_name: labelColumn,
        problem_type: problemType
      });
      if (revision !== datasetRevision.current) return;
      setDatasetPreview(result);
      if (Array.isArray(result.column_options)) {
        setColumnOptions(result.column_options.filter(Boolean));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : t.errDatasetPreviewFailed);
    } finally {
      setPreviewLoading(false);
    }
  }

  return {
    error, setError, commandPreview, setCommandPreview, formReady, uploadingFiles, datasetPreview,
    trainingRuleError,
    trainingArgs: {
      ...inputs,
      ...options,
      plm_model: plmModel,
      training_mode: trainingMode,
      transfer_model_dropdown: checkpoint,
      output_dir: outputDir
    },
    setup: {
      meta, emptySelectLabel, trainingMode, setTrainingMode, selectedFolder, setSelectedFolder, folderOptions,
      selectedModelPath, setSelectedModelPath, modelOptions, plmModel, setPlmModel, plmModelKeys, outputDir, setOutputDir,
      datasetSelection, setDatasetSelection, customDataSourceMode, setCustomDataSourceMode, onPreviewDataset,
      previewLoading, dataReady, datasetConfig, setDatasetConfig, datasetConfigKeys, datasetCustom, setDatasetCustom,
      trainFile, validFile, testFile, rejectedFiles, onUploadDatasetFile, selectSplit, onUseDatasetExample
    },
    settings: {
      meta, emptySelectLabel, datasetDefaults, selectableColumns, trainingRuleError, options, setOptions,
      lockByDatasetConfig: datasetSelection === "Pre-defined", ...requirements
    }
  };
}
