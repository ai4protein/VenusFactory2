import { ModelLabDataSource, ModelLabFileInput } from "../components/ModelLabSetup";
import { useSearchParams } from "react-router-dom";
import { initialProteinModel } from "../lib/modelPlazaNavigation";
import { QueueState, type QueueStatus } from "../components/QueueState";
import { JobNumber } from "../components/JobNumber";
import "../training-workspace.css";
import { JobHistory } from '../components/JobHistory';
import { useEffect, useMemo, useRef, useState } from "react";
import {
  fetchCustomModelMeta,
  fetchDatasetConfigDefaults,
  fetchModelConfig,
  fetchModelFolders,
  fetchModelsInFolder,
  previewDataset,
  previewTraining,
  uploadCustomModelDatasetFile,
  type CustomModelMeta,
  type DatasetConfigDefaults,
  type DatasetPreviewResult,
  type ModelOption
} from "../lib/customModelApi";
import { jobFailure, useCustomJobRun } from "../lib/useCustomJobRun";
import { SegmentedSwitch } from "../components/SegmentedSwitch";
import { WorkspaceFilePicker } from "../components/WorkspaceFilePicker";
import { useLang } from "../lib/i18n";
import { useDocumentMeta } from "../lib/useDocumentMeta";

const DEFAULT_METRICS = ["accuracy", "mcc", "f1", "precision", "recall", "auroc"];
const METRIC_COLORS = ["#4f77b3", "#4e9d76", "#b57a42", "#8b63a8", "#af4f6f", "#7a7a7a", "#2f8fdd", "#b07a1f"];
const STRUCTURE_MODELS = ["protssn", "prosst", "saprot"];
const SES_STRUCTURE_COLUMNS = ["foldseek_seq", "ss8_seq"];

const STRINGS = {
  en: {
    docTitle: "Train — VenusFactory2",
    docDescription: "Fine-tune protein language models with PEFT methods.",
    headerTitle: "Train a protein model",
    headerSubtitle: "Upload protein sequences and measurements, then train a model.",
    readonlyBanner: "Loading training options…",
    onlineUnavailable: "Online mode: unavailable",
    noOptions: "No options available",
    failedLoadMeta: "Failed to load metadata.",
    epoch: "Epoch",
    trainingMode: "Training Mode",
    trainingModeSwitch: "Training mode switch",
    fromScratch: "New model",
    continueTraining: "Continue Training",
    modelFolder: "Model collection",
    checkpoint: "Checkpoint",
    selectModel: "Select model",
    plmModel: "Protein model",
    outputDir: "Model name",
    outputName: "Output Name",
    dataset: "Dataset",
    datasetMode: "Dataset mode switch",
    custom: "Custom",
    defaultDataset: "Presets",
    datasetPath: "Dataset Path",
    source: "Data source",
    sourceMode: "Custom dataset source mode",
    hfPath: "Dataset ID",
    upload: "Upload",
    trainFileHfId: "Train File / HF id",
    hfPlaceholder: "hf dataset id or local dataset path",
    trainLabel: "Training data",
    validLabel: "Validation (optional)",
    testLabel: "Test (optional)",
    chooseFile: "Choose File",
    fromWorkspace: "From Library",
    useExample: "Use Example",
    previewDatasetBtn: "Preview Dataset",
    loading: "Loading...",
    datasetPreview: "Dataset Preview",
    sampleRows: "Sample Rows",
    noSampleRows: "No sample rows available.",
    noPreviewYet: "No dataset preview yet.",
    hyperParameters: "Training settings",
    datasetPresetsLocked: "Task settings follow the selected dataset.",
    taskSettings: "Task Settings",
    trainingMethod: "Training Method",
    pooling: "Pooling",
    structureSeq: "Structure Seq",
    pdbFolder: "PDB Folder",
    structureRequirePdb: "Selected structure model requires PDB Folder.",
    problemType: "Prediction type",
    numLabels: "Number of classes / outputs",
    labelColumn: "Measurement column",
    sequenceColumn: "Sequence Column",
    metrics: "Metrics",
    optimization: "Optimization",
    batchMode: "Batch Mode",
    batchSizeMode: "Batch Size Mode",
    batchTokenMode: "Batch Token Mode",
    batchSize: "Batch Size",
    batchToken: "Batch Token",
    scheduler: "Scheduler",
    learningRate: "Learning Rate",
    epochs: "Epochs",
    maxSeqLen: "Max Seq Len",
    gradAccum: "Grad Accum",
    maxGradNorm: "Max Grad Norm",
    numWorkers: "Num Workers",
    warmupSteps: "Warmup Steps",
    monitoring: "Monitoring",
    monitoredMetric: "Monitored Metric",
    monitoredStrategy: "Monitored Strategy",
    patience: "Patience",
    loraR: "LoRA r",
    loraAlpha: "LoRA alpha",
    loraDropout: "LoRA dropout",
    loraTargetModules: "LoRA target modules",
    enableWandb: "Enable wandb",
    wandbProject: "wandb Project",
    wandbEntity: "wandb Entity",
    previewCommand: "Preview Command",
    startTraining: "Submit training",
    abort: "Abort",
    outputPanel: "Run monitor",
    commandPreview: "Command Preview",
    clickPreview: "Click Preview Command to generate CLI command.",
    progress: "Progress",
    epochLabel: "Epoch",
    stepLabel: "Step",
    trainLossLabel: "Train Loss",
    valLossLabel: "Val Loss",
    valMetricEmpty: "Val Metric: -",
    trainingCurves: "Training Curves",
    lossCurve: "Loss Curve",
    validationMetrics: "Validation Metrics",
    trainLossSeries: "Train Loss",
    valLossSeries: "Val Loss",
    testResults: "Test Results",
    metricCol: "Metric",
    valueCol: "Value",
    noTestMetrics: "No test metrics yet.",
    downloadCsv: "Download CSV",
    noLogs: "No logs yet.",
    noFileSelected: "No file selected",
    statusIdle: "Idle",
    statusStarting: "Starting...",
    statusRunning: "Running",
    statusCompleted: "Completed",
    statusFailed: "Failed",
    statusAborted: "Aborted",
    errSesResidue: "ses-adapter cannot be used for residue-level training tasks.",
    errStructurePdb: "Structure PLM (ProSST/ProtSSN/SaProt) requires PDB Folder.",
    errSesNeedsCols: "ses-adapter requires selecting foldseek_seq and/or ss8_seq.",
    errSesDatasetCols: "ses-adapter requires selected structure columns in dataset files, or provide PDB Folder to generate them.",
    errFileUploadFailed: "File upload failed.",
    errDatasetPreviewFailed: "Dataset preview failed.",
    errPreviewCommandFailed: "Preview command failed.",
    errTrainingStreamFailed: "Training stream failed.",
    errTrainingFailed: "Training failed."
  },
  zh: {
    docTitle: "训练 — VenusFactory2",
    docDescription: "使用 PEFT 方法对蛋白质语言模型进行微调。",
    headerTitle: "微调蛋白模型",
    headerSubtitle: "上传蛋白序列与实验测量值，训练自己的预测模型。",
    readonlyBanner: "正在加载训练选项…",
    onlineUnavailable: "在线模式：不可用",
    noOptions: "暂无可选项",
    failedLoadMeta: "加载元数据失败。",
    epoch: "轮次",
    trainingMode: "训练模式",
    trainingModeSwitch: "训练模式切换",
    fromScratch: "新建模型",
    continueTraining: "继续训练",
    modelFolder: "模型集合",
    checkpoint: "检查点",
    selectModel: "请选择模型",
    plmModel: "蛋白基础模型",
    outputDir: "模型名称",
    outputName: "输出名称",
    dataset: "数据集",
    datasetMode: "数据集模式切换",
    custom: "自定义",
    defaultDataset: "默认",
    datasetPath: "数据集路径",
    source: "来源",
    sourceMode: "自定义数据集来源模式",
    hfPath: "HF 路径",
    upload: "上传",
    trainFileHfId: "训练文件 / HF id",
    hfPlaceholder: "HF 数据集 id 或本地数据集路径",
    trainLabel: "训练",
    validLabel: "验证集（可选）",
    testLabel: "测试集（可选）",
    chooseFile: "选择文件",
    fromWorkspace: "从文件库",
    useExample: "使用示例",
    previewDatasetBtn: "预览数据集",
    loading: "加载中…",
    datasetPreview: "数据集预览",
    sampleRows: "样本行",
    noSampleRows: "暂无样本行。",
    noPreviewYet: "暂无数据集预览。",
    hyperParameters: "训练设置",
    datasetPresetsLocked: "已使用所选数据集的任务设置。",
    taskSettings: "任务设置",
    trainingMethod: "训练方法",
    pooling: "池化方式",
    structureSeq: "结构序列",
    pdbFolder: "PDB 文件夹",
    structureRequirePdb: "所选结构模型需要提供 PDB 文件夹。",
    problemType: "任务类型",
    numLabels: "类别数",
    labelColumn: "测量值列",
    sequenceColumn: "序列列",
    metrics: "评估指标",
    optimization: "优化设置",
    batchMode: "批处理模式",
    batchSizeMode: "批次大小模式",
    batchTokenMode: "批次 Token 模式",
    batchSize: "批次大小",
    batchToken: "批次 Token 数",
    scheduler: "学习率调度",
    learningRate: "学习率",
    epochs: "训练轮数",
    maxSeqLen: "最大序列长度",
    gradAccum: "梯度累积",
    maxGradNorm: "梯度裁剪上限",
    numWorkers: "数据加载线程数",
    warmupSteps: "预热步数",
    monitoring: "监控与早停",
    monitoredMetric: "监控指标",
    monitoredStrategy: "监控策略",
    patience: "早停耐心",
    loraR: "LoRA r",
    loraAlpha: "LoRA alpha",
    loraDropout: "LoRA dropout",
    loraTargetModules: "LoRA 目标模块",
    enableWandb: "启用 wandb",
    wandbProject: "wandb 项目",
    wandbEntity: "wandb 用户/团队",
    previewCommand: "预览命令",
    startTraining: "提交训练",
    abort: "中止",
    outputPanel: "运行监控",
    commandPreview: "命令预览",
    clickPreview: "点击「预览命令」生成 CLI 命令。",
    progress: "进度",
    epochLabel: "轮次",
    stepLabel: "步数",
    trainLossLabel: "训练损失",
    valLossLabel: "验证损失",
    valMetricEmpty: "验证指标：-",
    trainingCurves: "训练曲线",
    lossCurve: "损失曲线",
    validationMetrics: "验证指标",
    trainLossSeries: "训练损失",
    valLossSeries: "验证损失",
    testResults: "测试结果",
    metricCol: "指标",
    valueCol: "数值",
    noTestMetrics: "暂无测试指标。",
    downloadCsv: "下载 CSV",
    noLogs: "暂无日志。",
    noFileSelected: "未选择文件",
    statusIdle: "空闲",
    statusStarting: "启动中…",
    statusRunning: "运行中",
    statusCompleted: "已完成",
    statusFailed: "失败",
    statusAborted: "已中止",
    errSesResidue: "ses-adapter 不能用于残基级训练任务。",
    errStructurePdb: "结构 PLM（ProSST/ProtSSN/SaProt）需要提供 PDB 文件夹。",
    errSesNeedsCols: "ses-adapter 需要勾选 foldseek_seq 和/或 ss8_seq。",
    errSesDatasetCols: "ses-adapter 需要数据集文件中包含所选结构列，或提供 PDB 文件夹以生成。",
    errFileUploadFailed: "文件上传失败。",
    errDatasetPreviewFailed: "数据集预览失败。",
    errPreviewCommandFailed: "预览命令失败。",
    errTrainingStreamFailed: "训练流失败。",
    errTrainingFailed: "训练失败。"
  }
};

function isNotFoundLikeError(message: string): boolean {
  const text = String(message || "").toLowerCase();
  return text.includes("404") || text.includes("not found") || text.includes('{"detail":"not found"}');
}

type LineSeries = { name: string; values: Array<number | null>; color: string };

function lastNumeric(values: Array<number | null>): number | null {
  for (let i = values.length - 1; i >= 0; i -= 1) {
    if (typeof values[i] === "number" && Number.isFinite(values[i])) return values[i] as number;
  }
  return null;
}

function formatMetricValue(v: number | null) {
  if (v == null || !Number.isFinite(v)) return "-";
  if (Math.abs(v) >= 100) return v.toFixed(2);
  if (Math.abs(v) >= 1) return v.toFixed(4);
  return v.toFixed(6);
}

function remapSeriesByEpoch(
  nextEpochs: number[],
  prevEpochs: number[],
  prevValues: Array<number | null>
): Array<number | null> {
  return nextEpochs.map((ep) => {
    const oldIdx = prevEpochs.indexOf(ep);
    return oldIdx >= 0 ? (prevValues[oldIdx] ?? null) : null;
  });
}

function mergeEpochs(prevEpochs: number[], incomingEpochs: number[]): number[] {
  const merged = new Set<number>([...prevEpochs, ...incomingEpochs]);
  return Array.from(merged).sort((a, b) => a - b);
}

function parseEpochMetricLogLine(line: string): {
  epoch: number;
  trainLoss?: number;
  valLoss?: number;
  valMetricName?: string;
  valMetricValue?: number;
} | null {
  const cleanedLine = line.replace(/\r/g, "").replace(/\x1B\[[0-?]*[ -/]*[@-~]/g, "");
  const trainMatch = cleanedLine.match(/Epoch\s+(\d+)(?:\s*\/\s*\d+)?\s+Train\s+Loss:\s*([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)/i);
  if (trainMatch) {
    const epoch = Number(trainMatch[1]);
    const trainLoss = Number(trainMatch[2]);
    if (Number.isFinite(epoch) && Number.isFinite(trainLoss)) {
      return { epoch, trainLoss };
    }
    return null;
  }
  const valLossMatch = cleanedLine.match(/Epoch\s+(\d+)(?:\s*\/\s*\d+)?\s+Val\s+Loss:\s*([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)/i);
  if (valLossMatch) {
    const epoch = Number(valLossMatch[1]);
    const valLoss = Number(valLossMatch[2]);
    if (Number.isFinite(epoch) && Number.isFinite(valLoss)) {
      return { epoch, valLoss };
    }
    return null;
  }
  const valMetricMatch = cleanedLine.match(
    /Epoch\s+(\d+)(?:\s*\/\s*\d+)?\s+Val\s+([A-Za-z0-9_\-]+):\s*([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)/i
  );
  if (!valMetricMatch) return null;
  const epoch = Number(valMetricMatch[1]);
  const valMetricName = String(valMetricMatch[2] || "").toLowerCase();
  const valMetricValue = Number(valMetricMatch[3]);
  if (!Number.isFinite(epoch) || !valMetricName || !Number.isFinite(valMetricValue)) return null;
  return { epoch, valMetricName, valMetricValue };
}

function isTrainingMetricsPayload(
  data: unknown
): data is { epochs: number[]; train_loss: Array<number | null>; val_loss: Array<number | null>; val_metrics: Record<string, Array<number | null>> } {
  if (!data || typeof data !== "object") return false;
  const d = data as Record<string, unknown>;
  if (!Array.isArray(d.epochs) || !Array.isArray(d.train_loss) || !Array.isArray(d.val_loss)) return false;
  if (!d.val_metrics || typeof d.val_metrics !== "object" || Array.isArray(d.val_metrics)) return false;
  return true;
}

function SimpleLineChart({
  title,
  xAxisLabel,
  epochs,
  series
}: {
  title: string;
  xAxisLabel: string;
  epochs: number[];
  series: LineSeries[];
}) {
  const width = 640;
  const height = 236;
  const paddingLeft = 54;
  const paddingRight = 16;
  const paddingTop = 12;
  const paddingBottom = 34;
  const axisTickFontSize = 13;
  const axisLabelFontSize = 13;
  const svgHeightPx = 228;
  const drawableW = width - paddingLeft - paddingRight;
  const drawableH = height - paddingTop - paddingBottom;
  const validValues = series.flatMap((s) => s.values.filter((v): v is number => typeof v === "number"));
  const yMin = validValues.length ? Math.min(...validValues) : 0;
  const yMax = validValues.length ? Math.max(...validValues) : 1;
  const yRange = yMax - yMin <= 1e-8 ? 1 : yMax - yMin;
  const xCount = Math.max(1, epochs.length - 1);
  const yTickCount = 5;
  const yTicks = Array.from({ length: yTickCount }, (_, idx) => {
    const ratio = idx / (yTickCount - 1);
    return yMax - ratio * yRange;
  });
  const xTickMax = 5;
  const xTickCount = Math.min(xTickMax, Math.max(2, epochs.length || 2));
  const xTickIndices = Array.from({ length: xTickCount }, (_, idx) => {
    if (epochs.length <= 1) return 0;
    return Math.round((idx / (xTickCount - 1)) * (epochs.length - 1));
  }).filter((v, i, arr) => arr.indexOf(v) === i);

  const formatAxisValue = (value: number) => {
    if (!Number.isFinite(value)) return "";
    if (Math.abs(value) >= 100) return value.toFixed(1);
    if (Math.abs(value) >= 10) return value.toFixed(2);
    if (Math.abs(value) >= 1) return value.toFixed(3);
    return value.toFixed(4);
  };

  const pointsForSeries = (values: Array<number | null>) =>
    values
      .map((v, idx) => {
        if (typeof v !== "number") return null;
        const x = paddingLeft + (idx / xCount) * drawableW;
        const y = paddingTop + (1 - (v - yMin) / yRange) * drawableH;
        return `${x},${y}`;
      })
      .filter(Boolean)
      .join(" ");

  const circlesForSeries = (values: Array<number | null>) =>
    values
      .map((v, idx) => {
        if (typeof v !== "number") return null;
        const x = paddingLeft + (idx / xCount) * drawableW;
        const y = paddingTop + (1 - (v - yMin) / yRange) * drawableH;
        return { x, y };
      })
      .filter((p): p is { x: number; y: number } => p !== null);

  return (
    <div className="custom-chart-card">
      <div className="custom-chart-title">{title}</div>
      <svg
        className="custom-chart-svg"
        style={{ height: `${svgHeightPx}px` }}
        viewBox={`0 0 ${width} ${height}`}
        preserveAspectRatio="xMidYMid meet"
        aria-label={title}
      >
        {yTicks.map((tick) => {
          const y = paddingTop + (1 - (tick - yMin) / yRange) * drawableH;
          return (
            <g key={`y-${tick}`}>
              <line x1={paddingLeft} y1={y} x2={width - paddingRight} y2={y} stroke="rgba(90,72,50,0.12)" />
              <text x={paddingLeft - 8} y={y + 4} textAnchor="end" fontSize={axisTickFontSize} fill="#776551">
                {formatAxisValue(tick)}
              </text>
            </g>
          );
        })}
        {xTickIndices.map((idx) => {
          const x = paddingLeft + (idx / xCount) * drawableW;
          const label = (epochs[idx] ?? idx) + 1;
          return (
            <g key={`x-${idx}`}>
              <line x1={x} y1={height - paddingBottom} x2={x} y2={height - paddingBottom + 4} stroke="rgba(90,72,50,0.35)" />
              <text x={x} y={height - 10} textAnchor="middle" fontSize={axisTickFontSize} fill="#776551">
                {label}
              </text>
            </g>
          );
        })}
        <line x1={paddingLeft} y1={height - paddingBottom} x2={width - paddingRight} y2={height - paddingBottom} stroke="rgba(90,72,50,0.35)" />
        <line x1={paddingLeft} y1={paddingTop} x2={paddingLeft} y2={height - paddingBottom} stroke="rgba(90,72,50,0.35)" />
        {series.map((s) => {
          const circles = circlesForSeries(s.values);
          return (
            <g key={s.name}>
              <polyline fill="none" stroke={s.color} strokeWidth="2.2" points={pointsForSeries(s.values)} />
              {circles.map((pt, idx) => (
                <circle key={`${s.name}-pt-${idx}`} cx={pt.x} cy={pt.y} r="2.4" fill={s.color} />
              ))}
            </g>
          );
        })}
        <text x={(paddingLeft + (width - paddingRight)) / 2} y={height - 4} textAnchor="middle" fontSize={axisLabelFontSize} fill="#6a5743">
          {xAxisLabel}
        </text>
      </svg>
      <div className="custom-chart-legend">
        {series.map((s) => (
          <span key={s.name}>
            <i style={{ background: s.color }} />
            {s.name}
          </span>
        ))}
      </div>
    </div>
  );
}

type CustomModelTrainingPageProps = {
  readonly?: boolean;
  workspaceEnabled?: boolean;
};

type DatasetSplit = "train" | "valid" | "test";

export function CustomModelTrainingPage({ readonly = false, workspaceEnabled = false }: CustomModelTrainingPageProps) {
  const { lang } = useLang();
  const t = useLang().t(STRINGS);
  useDocumentMeta({ title: t.docTitle, description: t.docDescription });
  const [searchParams] = useSearchParams();
  const requestedModel = searchParams.get("plm");
  const [meta, setMeta] = useState<CustomModelMeta | null>(null);
  const [queueStatus, setQueueStatus] = useState<QueueStatus>();
  const [jobNumber, setJobNumber] = useState("");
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
  const [problemType, setProblemType] = useState("single_label_classification");
  const [numLabels, setNumLabels] = useState(2);
  const [metrics, setMetrics] = useState<string[]>(DEFAULT_METRICS);
  const [sequenceColumn, setSequenceColumn] = useState("aa_seq");
  const [labelColumn, setLabelColumn] = useState("label");
  const [plmModel, setPlmModel] = useState("");
  const [trainingMethod, setTrainingMethod] = useState("full");
  const [poolingMethod, setPoolingMethod] = useState("mean");
  const [batchMode, setBatchMode] = useState<"Batch Size Mode" | "Batch Token Mode">("Batch Size Mode");
  const [batchSize, setBatchSize] = useState(8);
  const [batchToken, setBatchToken] = useState(4000);
  const [learningRate, setLearningRate] = useState(0.0005);
  const [numEpochs, setNumEpochs] = useState(20);
  const [maxSeqLen, setMaxSeqLen] = useState(1024);
  const [gradAccumulation, setGradAccumulation] = useState(1);
  const [warmupSteps, setWarmupSteps] = useState(0);
  const [scheduler, setScheduler] = useState("linear");
  const [outputModelName, setOutputModelName] = useState("best_model.pt");
  const [outputDir, setOutputDir] = useState("demo");
  const [wandbEnabled, setWandbEnabled] = useState(false);
  const [wandbProject, setWandbProject] = useState("");
  const [wandbEntity, setWandbEntity] = useState("");
  const [patience, setPatience] = useState(10);
  const [numWorkers, setNumWorkers] = useState(4);
  const [maxGradNorm, setMaxGradNorm] = useState(-1);
  const [structureSeq, setStructureSeq] = useState<string[]>([]);
  const [pdbDir, setPdbDir] = useState("");
  const [loraR, setLoraR] = useState(8);
  const [loraAlpha, setLoraAlpha] = useState(32);
  const [loraDropout, setLoraDropout] = useState(0.1);
  const [loraTargetModules, setLoraTargetModules] = useState("query,key,value");
  const [monitoredMetrics, setMonitoredMetrics] = useState("accuracy");
  const [monitoredStrategy, setMonitoredStrategy] = useState("max");

  const [folderOptions, setFolderOptions] = useState<string[]>([]);
  const [selectedFolder, setSelectedFolder] = useState("ckpt");
  const [modelOptions, setModelOptions] = useState<ModelOption[]>([]);
  const [selectedModelPath, setSelectedModelPath] = useState("");

  const [datasetPreview, setDatasetPreview] = useState<DatasetPreviewResult | null>(null);
  const [datasetRowsExpanded, setDatasetRowsExpanded] = useState(false);
  const [commandPreview, setCommandPreview] = useState("");
  const { run, running, canCancel, cancelling } = useCustomJobRun("training");
  const [statusText, setStatusText] = useState("");
  const [progress, setProgress] = useState(0);
  const [logs, setLogs] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [curveEpochs, setCurveEpochs] = useState<number[]>([]);
  const [trainLossSeries, setTrainLossSeries] = useState<Array<number | null>>([]);
  const [valLossSeries, setValLossSeries] = useState<Array<number | null>>([]);
  const [valMetricSeries, setValMetricSeries] = useState<Record<string, Array<number | null>>>({});
  const [testMetrics, setTestMetrics] = useState<Record<string, number>>({});
  const [testCsvUrl, setTestCsvUrl] = useState("");
  const [datasetDefaults, setDatasetDefaults] = useState<DatasetConfigDefaults | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const emptySelectLabel = !meta ? t.loading : t.noOptions;

  useEffect(() => {
    if (readonly) return;
    void (async () => {
      try {
        const data = await fetchCustomModelMeta();
        setMeta(data);
        const firstPlm = initialProteinModel(requestedModel, data.training_plm_models || data.plm_models);
        const firstDataset = Object.keys(data.dataset_configs)[0] || "";
        setPlmModel(firstPlm);
        setDatasetConfig(firstDataset);
      } catch (err) {
        setError(err instanceof Error ? err.message : t.failedLoadMeta);
      }
    })();
  }, [readonly, requestedModel]);

  useEffect(() => {
    if (readonly) return;
    if (trainingMode !== "Continue Training") return;
    void (async () => {
      try {
        const folders = await fetchModelFolders("ckpt");
        setFolderOptions(folders.folders.length ? folders.folders : ["ckpt"]);
      } catch {
        setFolderOptions(["ckpt"]);
      }
    })();
  }, [trainingMode, readonly]);

  useEffect(() => {
    if (readonly) return;
    if (trainingMode !== "Continue Training" || !selectedFolder) return;
    void (async () => {
      try {
        const models = await fetchModelsInFolder(selectedFolder);
        setModelOptions(models.models);
        setSelectedModelPath(models.models[0]?.path || "");
      } catch {
        setModelOptions([]);
        setSelectedModelPath("");
      }
    })();
  }, [trainingMode, selectedFolder, readonly]);

  useEffect(() => {
    if (readonly) return;
    if (!selectedModelPath || trainingMode !== "Continue Training") return;
    void (async () => {
      try {
        const cfg = (await fetchModelConfig(selectedModelPath)).config;
        if (typeof cfg.plm_model === "string" && meta) {
          const display = Object.entries(meta.training_plm_models || meta.plm_models).find(([, v]) => v === cfg.plm_model)?.[0];
          setPlmModel(display || "");
          if (!display) setError(lang === "zh" ? "此检查点的基础模型不适用于当前训练环境。" : "This checkpoint uses a protein model unavailable for training here.");
        }
        if (typeof cfg.training_method === "string") setTrainingMethod(cfg.training_method);
        if (typeof cfg.pooling_method === "string") setPoolingMethod(cfg.pooling_method);
        if (typeof cfg.problem_type === "string") setProblemType(cfg.problem_type);
        if (typeof cfg.num_labels === "number") setNumLabels(cfg.num_labels);
      } catch {
        // ignore optional config mismatch
      }
    })();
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
        if (typeof cfg.problem_type === "string") setProblemType(cfg.problem_type);
        if (typeof cfg.num_labels === "number") setNumLabels(cfg.num_labels);
        if (Array.isArray(cfg.metrics) && cfg.metrics.length > 0) setMetrics(cfg.metrics);
        if (typeof cfg.sequence_column_name === "string") setSequenceColumn(cfg.sequence_column_name);
        if (typeof cfg.label_column_name === "string") setLabelColumn(cfg.label_column_name);
        if (Array.isArray(cfg.structure_seq)) setStructureSeq(cfg.structure_seq);
        if (typeof cfg.pdb_dir === "string") setPdbDir(cfg.pdb_dir);
      } catch {
        if (!cancelled) setDatasetDefaults(null);
      }
    })();
    return () => { cancelled = true; };
  }, [datasetSelection, datasetConfig, readonly]);



  useEffect(() => {
    setDatasetRowsExpanded(Boolean(datasetPreview));
  }, [datasetPreview]);

  const isLora = useMemo(
    () => ["plm-lora", "plm-qlora", "plm-adalora", "plm-dora", "plm-ia3"].includes(trainingMethod),
    [trainingMethod]
  );
  const metricOptions = useMemo(
    () => (meta?.metrics_options && meta.metrics_options.length > 0 ? meta.metrics_options : DEFAULT_METRICS),
    [meta?.metrics_options]
  );
  const monitoredMetricOptions = useMemo(() => {
    const merged = new Set<string>([...metricOptions, ...metrics, monitoredMetrics]);
    return Array.from(merged).filter(Boolean);
  }, [metricOptions, metrics, monitoredMetrics]);
  const structureSeqOptions = useMemo(() => meta?.structure_seq_options || [], [meta?.structure_seq_options]);
  const selectableColumns = useMemo(() => {
    const merged = new Set<string>([...columnOptions, sequenceColumn, labelColumn]);
    return Array.from(merged).filter(Boolean);
  }, [columnOptions, sequenceColumn, labelColumn]);
  const schedulerOptions = useMemo(() => {
    const base = ["linear", "cosine", "step"];
    return base.includes(scheduler) ? base : [...base, scheduler].filter(Boolean);
  }, [scheduler]);
  const plmModelKeys = useMemo(() => Object.keys(meta?.plm_models || {}), [meta?.plm_models, meta?.training_plm_models]);
  const datasetConfigKeys = useMemo(() => Object.keys(meta?.dataset_configs || {}), [meta?.dataset_configs]);
  const isSesAdapter = useMemo(() => {
    const method = String(trainingMethod || "").toLowerCase();
    return method === "ses-adapter" || method === "ses_adapter";
  }, [trainingMethod]);
  const isStructurePlm = useMemo(() => {
    const modelHint = `${plmModel} ${selectedModelPath}`.toLowerCase();
    return STRUCTURE_MODELS.some((key) => modelHint.includes(key));
  }, [plmModel, selectedModelPath]);
  const showStructureSeq = isSesAdapter;
  const showPdbDir = isSesAdapter || isStructurePlm;
  const lockByDatasetConfig = datasetSelection === "Pre-defined";
  const structureSeqRequired = useMemo(
    () => structureSeq.filter((item) => SES_STRUCTURE_COLUMNS.includes(item)),
    [structureSeq]
  );
  const knownColumns = useMemo(() => {
    const previewCols = datasetPreview?.preview?.columns || [];
    return new Set<string>([...columnOptions, ...previewCols].map((x) => String(x || "").trim()).filter(Boolean));
  }, [columnOptions, datasetPreview]);
  const trainingRuleError = useMemo(() => {
    if (isSesAdapter && problemType.toLowerCase().startsWith("residue_")) {
      return t.errSesResidue;
    }
    if (isStructurePlm && !pdbDir.trim()) {
      return t.errStructurePdb;
    }
    if (isSesAdapter) {
      if (!structureSeqRequired.length) {
        return t.errSesNeedsCols;
      }
      if (!pdbDir.trim() && datasetSelection === "Custom" && structureSeqRequired.some((col) => !knownColumns.has(col))) {
        return t.errSesDatasetCols;
      }
    }
    return "";
  }, [isSesAdapter, problemType, isStructurePlm, pdbDir, structureSeqRequired, datasetSelection, knownColumns, t]);
  const effectiveDatasetCustom = useMemo(() => {
    if (datasetSelection !== "Custom" || customDataSourceMode !== "hf_local") return "";
    return datasetCustom;
  }, [datasetSelection, customDataSourceMode, datasetCustom]);
  const effectiveTrainFile = useMemo(() => {
    if (datasetSelection !== "Custom" || customDataSourceMode !== "upload") return "";
    return trainFile;
  }, [datasetSelection, customDataSourceMode, trainFile]);
  const effectiveValidFile = useMemo(() => {
    if (datasetSelection !== "Custom" || customDataSourceMode !== "upload") return "";
    return validFile;
  }, [datasetSelection, customDataSourceMode, validFile]);
  const effectiveTestFile = useMemo(() => {
    if (datasetSelection !== "Custom" || customDataSourceMode !== "upload") return "";
    return testFile;
  }, [datasetSelection, customDataSourceMode, testFile]);
  useEffect(() => {
    datasetRevision.current += 1;
    setDatasetPreview(null); setCommandPreview("");
  }, [datasetSelection, datasetConfig, customDataSourceMode, datasetCustom, trainFile, validFile, testFile, sequenceColumn, labelColumn, problemType]);
  useEffect(() => { setColumnOptions([]); }, [datasetSelection, datasetConfig, customDataSourceMode, datasetCustom]);
  const dataReady = datasetSelection === "Pre-defined" ? Boolean(datasetConfig)
    : customDataSourceMode === "upload" ? Boolean(trainFile) && !Object.keys(rejectedFiles).length
    : Boolean(datasetCustom.trim());
  function chooseProblemType(value: string) {
    setProblemType(value);
    const regression = value.includes("regression");
    setNumLabels(regression ? 1 : 2);
    setMetrics(regression ? ["mse", "spearman_corr"] : DEFAULT_METRICS);
    setMonitoredMetrics(regression ? "mse" : "accuracy");
    setMonitoredStrategy(regression ? "min" : "max");
  }
  function problemLabel(value: string) {
    const labels: Record<string, [string, string]> = {
      single_label_classification: ["Protein category (one class)", "蛋白类别（单标签）"],
      multi_label_classification: ["Protein categories (multiple labels)", "蛋白类别（多标签）"],
      regression: ["Measured value, e.g. activity or solubility", "测量数值，如活性、溶解度"],
      residue_single_label_classification: ["Residue category (one class)", "残基类别（单标签）"],
      residue_multi_label_classification: ["Residue categories (multiple labels)", "残基类别（多标签）"],
      residue_regression: ["Measured value per residue", "每个残基的测量数值"]
    };
    return labels[value]?.[lang === "zh" ? 1 : 0] || value;
  }
  const formReady = dataReady && Boolean(plmModel) && (trainingMode !== "Continue Training" || Boolean(selectedModelPath)) && !trainingRuleError && !uploadingFiles;
  const latestEpoch = curveEpochs.length ? curveEpochs[curveEpochs.length - 1] : null;
  const latestTrainLoss = lastNumeric(trainLossSeries);
  const latestValLoss = lastNumeric(valLossSeries);
  const bestValMetric = useMemo(() => {
    const keys = Object.keys(valMetricSeries);
    if (!keys.length) return null;
    const key = keys[0];
    const latest = lastNumeric(valMetricSeries[key] || []);
    if (latest == null) return null;
    return { key, value: latest };
  }, [valMetricSeries]);
  const validationChartSeries = useMemo(() => {
    const selected = metrics.map((m) => String(m || "").trim().toLowerCase()).filter(Boolean);
    const existing = Object.keys(valMetricSeries);
    const ordered = Array.from(new Set([...selected, ...existing]));
    return ordered.map((name, idx) => ({
      name: name.toUpperCase(),
      values: valMetricSeries[name] || new Array(curveEpochs.length).fill(null),
      color: METRIC_COLORS[idx % METRIC_COLORS.length]
    }));
  }, [metrics, valMetricSeries, curveEpochs.length]);
  const stepText = useMemo(() => {
    const statusStep = statusText.match(/(?:step|iter(?:ation)?)\s*[:=]?\s*(\d+)(?:\s*\/\s*(\d+))?/i);
    if (statusStep) {
      return statusStep[2] ? `${statusStep[1]}/${statusStep[2]}` : statusStep[1];
    }
    for (let i = logs.length - 1; i >= 0 && i >= logs.length - 40; i -= 1) {
      const m = logs[i].match(/(?:step|iter(?:ation)?)\s*[:=]?\s*(\d+)(?:\s*\/\s*(\d+))?/i);
      if (m) return m[2] ? `${m[1]}/${m[2]}` : m[1];
    }
    return null;
  }, [logs, statusText]);
  const visibleError = readonly && isNotFoundLikeError(error) ? "" : error;

  function toggleMetric(metric: string) {
    setMetrics((prev) => (prev.includes(metric) ? prev.filter((x) => x !== metric) : [...prev, metric]));
  }

  function toggleStructureSeqOption(option: string) {
    setStructureSeq((prev) => (prev.includes(option) ? prev.filter((x) => x !== option) : [...prev, option]));
  }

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
        if (result.columns.includes("aa_seq")) setSequenceColumn("aa_seq");
        if (result.columns.includes("label")) setLabelColumn("label");
      }
    } catch (err) {
      setRejectedFiles(previous => ({ ...previous, [kind]: file.name }));
      setError(err instanceof Error ? err.message : t.errFileUploadFailed);
    } finally { setUploadingFiles(n => n - 1); }
  }

  async function onUseDatasetExample(kind: "train" | "valid" | "test") {
    if (readonly) return;
    const aminoAcids = "ACDEFGHIKLMNPQRSTVWY";
    const marker = kind === "train" ? "AA" : kind === "valid" ? "CC" : "DD";
    const rows = Array.from({ length: 40 }, (_, i) => `MKTAYIAKQRQISFVKSHFSRQ${marker}${aminoAcids[i % 20]}${i < 20 ? "A" : "C"},${i % 2}`);
    const content = "aa_seq,label\n" + rows.join("\n") + "\n";
    const file = new File([content], `${kind}_example.csv`, { type: "text/csv" });
    await onUploadDatasetFile(file, kind);
  }


  function syncProgressToEpoch(epoch: number) {
    const totalEpochs = Number(numEpochs) || 0;
    if (totalEpochs <= 0) return;
    const p = Math.max(0, Math.min(0.98, (epoch + 1) / totalEpochs));
    setProgress((prev) => Math.max(prev, p));
    setStatusText(`Epoch ${epoch + 1}/${totalEpochs}`);
  }

  function applyCurveUpdateFromParsedLog(parsed: {
    epoch: number;
    trainLoss?: number;
    valLoss?: number;
    valMetricName?: string;
    valMetricValue?: number;
  }) {
    setCurveEpochs((prevEpochs) => {
      const nextEpochs = prevEpochs.includes(parsed.epoch)
        ? [...prevEpochs]
        : [...prevEpochs, parsed.epoch].sort((a, b) => a - b);
      const epochIdx = nextEpochs.indexOf(parsed.epoch);

      if (typeof parsed.trainLoss === "number" && Number.isFinite(parsed.trainLoss)) {
        setTrainLossSeries((prev) => {
          const next = remapSeriesByEpoch(nextEpochs, prevEpochs, prev);
          next[epochIdx] = parsed.trainLoss as number;
          return next;
        });
      }
      if (typeof parsed.valLoss === "number" && Number.isFinite(parsed.valLoss)) {
        setValLossSeries((prev) => {
          const next = remapSeriesByEpoch(nextEpochs, prevEpochs, prev);
          next[epochIdx] = parsed.valLoss as number;
          return next;
        });
      }
      if (parsed.valMetricName && typeof parsed.valMetricValue === "number" && Number.isFinite(parsed.valMetricValue)) {
        setValMetricSeries((prev) => {
          const next: Record<string, Array<number | null>> = {};
          for (const [key, values] of Object.entries(prev)) {
            next[key] = remapSeriesByEpoch(nextEpochs, prevEpochs, values);
          }
          if (!next[parsed.valMetricName as string]) {
            next[parsed.valMetricName as string] = new Array(nextEpochs.length).fill(null);
          }
          next[parsed.valMetricName as string][epochIdx] = parsed.valMetricValue as number;
          return next;
        });
      }
      return nextEpochs;
    });
    syncProgressToEpoch(parsed.epoch);
  }

  function reconcileCurveFromMetrics(metrics: {
    epochs: number[];
    train_loss: Array<number | null>;
    val_loss: Array<number | null>;
    val_metrics: Record<string, Array<number | null>>;
  }) {
    setCurveEpochs((prevEpochs) => {
      const nextEpochs = mergeEpochs(prevEpochs, metrics.epochs);
      const metricEpochs = metrics.epochs;
      const incomingTrain = metrics.train_loss;
      const incomingValLoss = metrics.val_loss;
      const incomingValMetrics = metrics.val_metrics;

      setTrainLossSeries((prev) => {
        const next = remapSeriesByEpoch(nextEpochs, prevEpochs, prev);
        nextEpochs.forEach((ep, idx) => {
          const incomingIdx = metricEpochs.indexOf(ep);
          const incoming = incomingIdx >= 0 ? incomingTrain[incomingIdx] : null;
          if ((next[idx] == null || !Number.isFinite(next[idx] as number)) && typeof incoming === "number" && Number.isFinite(incoming)) {
            next[idx] = incoming;
          }
        });
        return next;
      });

      setValLossSeries((prev) => {
        const next = remapSeriesByEpoch(nextEpochs, prevEpochs, prev);
        nextEpochs.forEach((ep, idx) => {
          const incomingIdx = metricEpochs.indexOf(ep);
          const incoming = incomingIdx >= 0 ? incomingValLoss[incomingIdx] : null;
          if ((next[idx] == null || !Number.isFinite(next[idx] as number)) && typeof incoming === "number" && Number.isFinite(incoming)) {
            next[idx] = incoming;
          }
        });
        return next;
      });

      setValMetricSeries((prev) => {
        const next: Record<string, Array<number | null>> = {};
        const metricKeys = new Set<string>([...Object.keys(prev), ...Object.keys(incomingValMetrics)]);
        for (const key of metricKeys) {
          const prevValues = prev[key] || [];
          const incomingValues = incomingValMetrics[key] || [];
          const remapped = remapSeriesByEpoch(nextEpochs, prevEpochs, prevValues);
          nextEpochs.forEach((ep, idx) => {
            const incomingIdx = metricEpochs.indexOf(ep);
            const incoming = incomingIdx >= 0 ? incomingValues[incomingIdx] : null;
            if ((remapped[idx] == null || !Number.isFinite(remapped[idx] as number)) && typeof incoming === "number" && Number.isFinite(incoming)) {
              remapped[idx] = incoming;
            }
          });
          next[key] = remapped;
        }
        return next;
      });
      return nextEpochs;
    });

    const latestEpoch = metrics.epochs.length ? Number(metrics.epochs[metrics.epochs.length - 1]) : NaN;
    if (Number.isFinite(latestEpoch)) {
      syncProgressToEpoch(latestEpoch);
    }
  }

  const trainingArgs = useMemo(
    () => ({
      plm_model: plmModel,
      training_mode: trainingMode,
      transfer_model_dropdown: selectedModelPath,
      dataset_selection: datasetSelection,
      dataset_config: datasetConfig,
      dataset_custom: effectiveDatasetCustom,
      train_file: effectiveTrainFile,
      valid_file: effectiveValidFile,
      test_file: effectiveTestFile,
      problem_type: problemType,
      num_labels: numLabels,
      metrics,
      training_method: trainingMethod,
      pooling_method: poolingMethod,
      sequence_column_name: sequenceColumn,
      label_column_name: labelColumn,
      batch_mode: batchMode,
      batch_size: batchSize,
      batch_token: batchToken,
      learning_rate: learningRate,
      num_epochs: numEpochs,
      max_seq_len: maxSeqLen,
      gradient_accumulation_steps: gradAccumulation,
      warmup_steps: warmupSteps,
      scheduler,
      output_model_name: outputModelName,
      output_dir: outputDir,
      wandb_enabled: wandbEnabled,
      wandb_project: wandbProject,
      wandb_entity: wandbEntity,
      patience,
      num_workers: numWorkers,
      max_grad_norm: maxGradNorm,
      structure_seq: structureSeq,
      pdb_dir: pdbDir,
      lora_r: loraR,
      lora_alpha: loraAlpha,
      lora_dropout: loraDropout,
      lora_target_modules: loraTargetModules,
      monitored_metrics: monitoredMetrics,
      monitored_strategy: monitoredStrategy
    }),
    [
      plmModel,
      trainingMode,
      selectedModelPath,
      datasetSelection,
      customDataSourceMode,
      datasetConfig,
      datasetCustom,
      trainFile,
      validFile,
      testFile,
      problemType,
      numLabels,
      metrics,
      trainingMethod,
      poolingMethod,
      sequenceColumn,
      labelColumn,
      batchMode,
      batchSize,
      batchToken,
      learningRate,
      numEpochs,
      maxSeqLen,
      gradAccumulation,
      warmupSteps,
      scheduler,
      outputModelName,
      outputDir,
      wandbEnabled,
      wandbProject,
      wandbEntity,
      patience,
      numWorkers,
      maxGradNorm,
      structureSeq,
      pdbDir,
      loraR,
      loraAlpha,
      loraDropout,
      loraTargetModules,
      monitoredMetrics,
      monitoredStrategy
    ]
  );

  async function onPreviewDataset() {
    setError("");
    setPreviewLoading(true);
    const revision = datasetRevision.current;
    try {
      const result = await previewDataset({
        dataset_selection: datasetSelection,
        dataset_config: datasetConfig,
        dataset_custom: effectiveDatasetCustom,
        train_file: effectiveTrainFile,
        valid_file: effectiveValidFile,
        test_file: effectiveTestFile,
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

  async function onPreviewCommand() {
    setError("");
    if (trainingRuleError) {
      setError(trainingRuleError);
      return;
    }
    try {
      const data = await previewTraining(trainingArgs);
      setCommandPreview(data.command);
    } catch (err) {
      setError(err instanceof Error ? err.message : t.errPreviewCommandFailed);
    }
  }

  async function onStart() {
    if (run.busy || !formReady) return;
    setQueueStatus(undefined); setJobNumber("");
    setError("");
    setLogs([]);
    setProgress(0);
    setStatusText(t.statusStarting);
    setCurveEpochs([]);
    setTrainLossSeries([]);
    setValLossSeries([]);
    setValMetricSeries({});
    setTestMetrics({});
    setTestCsvUrl("");
    try {
      await run.start(trainingArgs, (evt) => {
        if (evt.type === "start") {
          setCommandPreview(evt.data.command || "");
          setJobNumber(evt.data.job_number || evt.data.run_id);
          setStatusText(lang === "zh" ? "已提交" : "Submitted");
          return;
        }
        if (evt.type === "queue") {
          setQueueStatus(evt.data);
          setStatusText(evt.data.cancel_requested ? (lang === 'zh' ? '正在停止…' : 'Stopping…') : evt.data.status === 'queued' ? (lang === 'zh' ? '等待计算资源 · 队列位置 ' : 'Waiting for resources · Queue position ') + evt.data.position : t.statusRunning);
          return;
        }
        if (evt.type === "progress") {
          const nextProgress = Number.isFinite(evt.data.progress) ? evt.data.progress : 0;
          const nextMessage = evt.data.message || t.statusRunning;
          if (!nextMessage.startsWith("Epoch ")) return;
          setProgress((prev) => Math.max(prev, nextProgress));
          setStatusText(nextMessage);
          return;
        }
        if (evt.type === "log") {
          if (evt.data.line) {
            setLogs((prev) => [...prev, evt.data.line]);
            const parsed = parseEpochMetricLogLine(evt.data.line);
            if (parsed) {
              applyCurveUpdateFromParsedLog(parsed);
            }
          }
          return;
        }
        if (evt.type === "training_metrics") {
          if (!isTrainingMetricsPayload(evt.data)) return;
          reconcileCurveFromMetrics(evt.data);
          return;
        }
        if (evt.type === "test_results") {
          setTestMetrics(evt.data.metrics || {});
          if (evt.data.csv_download_url) setTestCsvUrl(evt.data.csv_download_url);
          return;
        }
        if (evt.type === "error") {
          setError(evt.data.message || t.errTrainingStreamFailed);
          return;
        }
        if (evt.type === "done") {
          if (isTrainingMetricsPayload(evt.data.training_metrics)) {
            setCurveEpochs(evt.data.training_metrics.epochs);
            setTrainLossSeries(evt.data.training_metrics.train_loss);
            setValLossSeries(evt.data.training_metrics.val_loss);
            setValMetricSeries(evt.data.training_metrics.val_metrics);
          }
          setStatusText(evt.data.message || (evt.data.success ? t.statusCompleted : t.statusFailed));
          setProgress((prev) => (evt.data.success ? 1 : prev));
          if (evt.data.csv_download_url) setTestCsvUrl(evt.data.csv_download_url);
          if (evt.data.test_metrics) setTestMetrics(evt.data.test_metrics);
        }
      });
    } catch (err) {
      const failure = jobFailure(err, lang, t.errTrainingFailed, t.statusFailed);
      setError(failure.message);
      setStatusText(failure.status);
    }
  }

  async function onAbort() {
    try { await run.cancel(); }
    catch (err) { setError(err instanceof Error ? err.message : t.errTrainingFailed); }
  }

  return (
    <div className={`custom-model-page model-lab-page training-page ${readonly ? "readonly-mode" : ""}`}>
      <header className="chat-header">
        <div>
          <h2>{t.headerTitle}</h2>
          <p>{t.headerSubtitle}</p>
        </div>
        <div className={`run-status-bar ${running ? "running" : "stopped"}`}>
          <span className="run-status-dot" />
          <span className="run-status-text">{cancelling ? (lang === "zh" ? "正在取消…" : "Cancelling…") : statusText || t.statusIdle}</span>
        </div>
      </header><JobHistory customTask="training"/>
      {meta?.online_training && <div className="training-model-note">ESM2 8M</div>}
      {readonly && (
        <div className="readonly-banner" role="status" aria-live="polite">
          {t.readonlyBanner}
        </div>
      )}

      <section className="custom-model-grid">
        <aside className="chat-panel left custom-model-controls">
          <fieldset className="readonly-fieldset" disabled={readonly || running || uploadingFiles > 0}>
          <div className="lab-setup-stack">
            <section className="custom-section-card lab-model-card">
              <div className="lab-card-heading">
                <h3>
                {t.trainingMode}</h3>
                <SegmentedSwitch
                  value={trainingMode}
                  onChange={setTrainingMode}
                  ariaLabel={t.trainingModeSwitch}
                  className="lab-mode-switch"
                  options={[
                    { value: "From Scratch", label: t.fromScratch },
                    { value: "Continue Training", label: t.continueTraining }
                  ]}
                />
              </div>

              <div className="lab-model-fields">
{trainingMode === "Continue Training" && (
                <>
                  <label className="lab-field">{t.modelFolder}
                    <select value={selectedFolder} onChange={(e) => setSelectedFolder(e.target.value)}>
                      {folderOptions.length === 0 && <option value="">{emptySelectLabel}</option>}
                      {folderOptions.map((f) => <option key={f} value={f}>{f}</option>)}
                    </select>
                  </label>
                  <label className="lab-field">{t.checkpoint}
                    <select value={selectedModelPath} onChange={(e) => setSelectedModelPath(e.target.value)}>
                      <option value="">{t.selectModel}</option>
                      {modelOptions.map((m) => <option key={m.path} value={m.path}>{m.label}</option>)}
                    </select>
                  </label>
                </>
              )}

              {trainingMode === "From Scratch" && (
                <>
                  <label className="lab-field">{t.plmModel}
                    <select value={plmModel} onChange={(e) => setPlmModel(e.target.value)}>
                      {plmModelKeys.length === 0 && <option value="">{emptySelectLabel}</option>}
                      {plmModelKeys.map((k) => { const unavailable = Boolean(meta?.online_training && !meta?.training_plm_models?.[k]); return <option key={k} value={k} disabled={unavailable}>{k}{unavailable ? (lang === "zh" ? " · 本地运行" : " · Local only") : ""}</option>; })}
                    </select>
                  </label>
                  <label className="lab-field">{t.outputDir}
                    <input value={outputDir} onChange={(e) => setOutputDir(e.target.value)} />
                  </label>

                </>
              )}
              </div>
            </section>

            <ModelLabDataSource
              value={datasetSelection === "Pre-defined" ? "preset" : customDataSourceMode}
              onChange={(value) => {
                setDatasetSelection(value === "preset" ? "Pre-defined" : "Custom");
                if (value !== "preset") setCustomDataSourceMode(value);
              }}
              action={<button type="button" className="custom-btn-secondary" onClick={() => void onPreviewDataset()} disabled={previewLoading || !dataReady}>
                {previewLoading ? t.loading : t.previewDatasetBtn}
              </button>}
            >
              {datasetSelection === "Pre-defined" ? (
                <label className="lab-field">
                      {lang === "zh" ? "内置数据集" : "Built-in dataset"}
                      <select value={datasetConfig} onChange={(e) => setDatasetConfig(e.target.value)}>
                        {datasetConfigKeys.length === 0 && <option value="">{emptySelectLabel}</option>}
                        {datasetConfigKeys.map((k) => <option key={k} value={k}>{k}</option>)}
                      </select>
                    </label>
              ) : customDataSourceMode === "hf_local" ? (
                <label className="lab-field">
                          {t.trainFileHfId}
                          <input
                            value={datasetCustom}
                            onChange={(e) => setDatasetCustom(e.target.value)}
                            placeholder={t.hfPlaceholder}
                          />
                        </label>
              ) : (
                <>
              <ModelLabFileInput label={t.trainLabel} value={trainFile} rejectedName={rejectedFiles.train} workspaceEnabled={workspaceEnabled}
                disabled={readonly || running || uploadingFiles > 0}
                onUpload={(file) => void onUploadDatasetFile(file, "train")}
                onPick={path => selectSplit("train", path)} onExample={() => void onUseDatasetExample("train")}
                onClear={() => selectSplit("train", "")} />
              <p className="lab-data-hint">{lang === "zh" ? "表格需包含蛋白序列和测量值。单表按相同序列分组，约 80/10/10 划分训练、验证和测试集。" : "Include protein sequences and measurements. A single table is split approximately 80/10/10 for training, validation and testing, keeping identical sequences together."}</p>
              <details className="lab-optional-splits">
                <summary>{lang === "zh" ? "单独提供验证集与测试集（可选）" : "Separate validation and test data (optional)"}</summary>
                <div className="lab-split-files">
                  <ModelLabFileInput label={t.validLabel} value={validFile} rejectedName={rejectedFiles.valid} workspaceEnabled={workspaceEnabled}
                disabled={readonly || running || uploadingFiles > 0}
                onUpload={(file) => void onUploadDatasetFile(file, "valid")}
                onPick={path => selectSplit("valid", path)} onExample={() => void onUseDatasetExample("valid")}
                onClear={() => selectSplit("valid", "")} />
                  <ModelLabFileInput label={t.testLabel} value={testFile} rejectedName={rejectedFiles.test} workspaceEnabled={workspaceEnabled}
                disabled={readonly || running || uploadingFiles > 0}
                onUpload={(file) => void onUploadDatasetFile(file, "test")}
                onPick={path => selectSplit("test", path)} onExample={() => void onUseDatasetExample("test")}
                onClear={() => selectSplit("test", "")} />
                </div>
              </details>
            </>
              )}
            </ModelLabDataSource>
          </div>
          </fieldset>
        </aside>

        <section className="custom-bottom-split">
          <aside className="chat-panel left custom-bottom-left custom-model-controls">
          <fieldset className="readonly-fieldset" disabled={readonly || running || uploadingFiles > 0}>
          <section className="custom-section-card custom-section-wide custom-dataset-preview-card">
            <div className="custom-dataset-preview-header">
              <h3 className="custom-panel-title custom-dataset-preview-title">{t.datasetPreview}</h3>
              {datasetPreview && (
                <div className="custom-dataset-preview-controls">
                  <span className="custom-dataset-preview-stats-compact" aria-label={`Train ${datasetPreview.stats.train}, Validation ${datasetPreview.stats.validation}, Test ${datasetPreview.stats.test}`}>
                    {lang === "zh" ? "训练" : "Train"} {datasetPreview.stats.train} · {lang === "zh" ? "验证" : "Validation"} {datasetPreview.stats.validation} · {lang === "zh" ? "测试" : "Test"} {datasetPreview.stats.test}
                  </span>
                  {datasetPreview.preview.columns.length > 0 && datasetPreview.preview.rows.length > 0 && (
                    <button
                      type="button"
                      className="custom-preview-toggle-btn"
                      onClick={() => setDatasetRowsExpanded((prev) => !prev)}
                      aria-expanded={datasetRowsExpanded}
                    >
                      {datasetRowsExpanded ? "▾" : "▸"} {t.sampleRows} ({datasetPreview.preview.rows.length})
                    </button>
                  )}
                </div>
              )}
            </div>
            {datasetPreview ? (
              <>
                {datasetPreview.preview.columns.length > 0 && datasetPreview.preview.rows.length > 0 ? (
                  <div className={`custom-preview-body ${datasetRowsExpanded ? "expanded" : "collapsed"}`}>
                    {datasetRowsExpanded ? (
                      <div className="custom-table-wrap">
                        <table className="custom-preview-table">
                          <thead>
                            <tr>
                              {datasetPreview.preview.columns.map((col) => (
                                <th key={col}>{col}</th>
                              ))}
                            </tr>
                          </thead>
                          <tbody>
                            {datasetPreview.preview.rows.map((row, idx) => (
                              <tr key={idx}>
                                {datasetPreview.preview.columns.map((col) => (
                                  <td key={`${idx}-${col}`}>{String(row[col] ?? "-")}</td>
                                ))}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ) : null}
                  </div>
                ) : (
                  <p>{t.noSampleRows}</p>
                )}
              </>
            ) : (
              <p>{t.noPreviewYet}</p>
            )}
          </section>
          <section className="custom-section-card custom-section-wide">
            <h3 className="custom-panel-title">{t.hyperParameters}</h3>
            <div className="custom-advanced-grid custom-advanced-panel">
            {lockByDatasetConfig && (
              <div className="custom-readonly-note custom-field-span-full">
                {t.datasetPresetsLocked}
              </div>
            )}
            <div className="custom-param-group-title custom-field-span-full">{t.taskSettings}</div>
            <label className="left-controls custom-field-short">{t.problemType}
              <select value={problemType} onChange={(e) => chooseProblemType(e.target.value)} disabled={lockByDatasetConfig}>
                {(meta?.problem_types || []).length === 0 && <option value="">{emptySelectLabel}</option>}
                {(meta?.problem_types || []).map((x) => <option key={x} value={x}>{problemLabel(x)}</option>)}
              </select>
            </label>
            <label className="left-controls custom-field-short">{t.numLabels}<input type="number" value={numLabels} onChange={(e) => setNumLabels(Number(e.target.value) || 1)} disabled={lockByDatasetConfig} /></label>
            <label className="left-controls custom-field-short">{t.labelColumn}
              {selectableColumns.length > 0 && !lockByDatasetConfig ? (
                <select value={labelColumn} onChange={(e) => setLabelColumn(e.target.value)}>
                  {selectableColumns.map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              ) : (
                <input value={labelColumn} onChange={(e) => setLabelColumn(e.target.value)} disabled={lockByDatasetConfig} />
              )}
            </label>
            <label className="left-controls custom-field-short">{t.sequenceColumn}
              {selectableColumns.length > 0 && !lockByDatasetConfig ? (
                <select value={sequenceColumn} onChange={(e) => setSequenceColumn(e.target.value)}>
                  {selectableColumns.map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              ) : (
                <input value={sequenceColumn} onChange={(e) => setSequenceColumn(e.target.value)} disabled={lockByDatasetConfig} />
              )}
            </label>
            <details className="model-lab-advanced custom-field-span-full"><summary>{lang === "zh" ? "高级训练设置" : "Advanced training settings"}</summary><div className="custom-advanced-grid">
            <div className="left-controls custom-field-span-full">
              <span>{t.metrics}</span>
              <div className="custom-multi-grid">
                {metricOptions.map((item) => {
                  const checked = metrics.includes(item);
                  return (
                    <button
                      key={item}
                      type="button"
                      className={`custom-multi-item ${checked ? "active" : ""}`}
                      aria-pressed={checked}
                      onClick={() => toggleMetric(item)}
                      disabled={lockByDatasetConfig}
                    >
                      <span className="custom-multi-item-label">{item}</span>
                    </button>
                  );
                })}
              </div>
            </div>
            <label className="left-controls custom-field-short">{t.trainingMethod}
              <select value={trainingMethod} onChange={(e) => setTrainingMethod(e.target.value)}>
                {(meta?.training_methods || []).length === 0 && <option value="">{emptySelectLabel}</option>}
                {(meta?.training_methods || []).map((x) => <option key={x} value={x}>{x}</option>)}
              </select>
            </label>
            <label className="left-controls custom-field-short">{t.pooling}
              <select value={poolingMethod} onChange={(e) => setPoolingMethod(e.target.value)}>
                {(meta?.pooling_methods || []).length === 0 && <option value="">{emptySelectLabel}</option>}
                {(meta?.pooling_methods || []).map((x) => <option key={x} value={x}>{x}</option>)}
              </select>
            </label>
            {(showStructureSeq || showPdbDir) && (
              <>
                {showStructureSeq && (
                  <div className="left-controls custom-field-span-2">
                    <span>{t.structureSeq}</span>
                    <div className="custom-multi-grid">
                      {structureSeqOptions.map((item) => {
                        const checked = structureSeq.includes(item);
                        return (
                          <button
                            key={item}
                            type="button"
                            className={`custom-multi-item ${checked ? "active" : ""}`}
                            aria-pressed={checked}
                            onClick={() => toggleStructureSeqOption(item)}
                            disabled={lockByDatasetConfig}
                          >
                            <span className="custom-multi-item-label">{item}</span>
                          </button>
                        );
                      })}
                    </div>
                  </div>
                )}
                {showPdbDir && (
                  <label className="left-controls custom-field-short">{t.pdbFolder}<input value={pdbDir} onChange={(e) => setPdbDir(e.target.value)} disabled={lockByDatasetConfig && Boolean(datasetDefaults?.pdb_dir)} /></label>
                )}
              </>
            )}
            {isStructurePlm && (
              <div className="custom-readonly-note custom-field-span-full">
                {t.structureRequirePdb}
              </div>
            )}
            {trainingRuleError && <div className="custom-readonly-note custom-field-span-full">{trainingRuleError}</div>}
            <div className="custom-field-span-full" />
            <div className="custom-param-group-title custom-field-span-full">{t.optimization}</div>
            <label className="left-controls custom-field-short">{t.batchMode}
              <select value={batchMode} onChange={(e) => setBatchMode(e.target.value as "Batch Size Mode" | "Batch Token Mode")}>
                <option value="Batch Size Mode">{t.batchSizeMode}</option>
                <option value="Batch Token Mode">{t.batchTokenMode}</option>
              </select>
            </label>
            {batchMode === "Batch Size Mode" ? (
              <label className="left-controls custom-field-short">{t.batchSize}<input type="number" value={batchSize} onChange={(e) => setBatchSize(Number(e.target.value) || 1)} /></label>
            ) : (
              <label className="left-controls custom-field-short">{t.batchToken}<input type="number" value={batchToken} onChange={(e) => setBatchToken(Number(e.target.value) || 1000)} /></label>
            )}
            <label className="left-controls custom-field-short">{t.scheduler}
              <select value={scheduler} onChange={(e) => setScheduler(e.target.value)}>
                {schedulerOptions.map((x) => (
                  <option key={x} value={x}>
                    {x}
                  </option>
                ))}
              </select>
            </label>
            <label className="left-controls custom-field-short">{t.learningRate}<input type="number" step="0.0001" value={learningRate} onChange={(e) => setLearningRate(Number(e.target.value) || 0)} /></label>
            <label className="left-controls custom-field-short">{t.epochs}<input type="number" value={numEpochs} onChange={(e) => setNumEpochs(Number(e.target.value) || 1)} /></label>
            <label className="left-controls custom-field-short">{t.maxSeqLen}<input type="number" value={maxSeqLen} onChange={(e) => setMaxSeqLen(Number(e.target.value) || 1)} /></label>
<label className="left-controls custom-field-short">{t.outputName}<input value={outputModelName} onChange={e => setOutputModelName(e.target.value)}/></label>
            <label className="left-controls custom-field-short">{t.gradAccum}<input type="number" value={gradAccumulation} onChange={(e) => setGradAccumulation(Number(e.target.value) || 1)} /></label>
            <label className="left-controls custom-field-short">{t.maxGradNorm}<input type="number" value={maxGradNorm} onChange={(e) => setMaxGradNorm(Number(e.target.value))} /></label>
            <label className="left-controls custom-field-short">{t.numWorkers}<input type="number" value={numWorkers} onChange={(e) => setNumWorkers(Number(e.target.value) || 0)} /></label>
            <label className="left-controls custom-field-short">{t.warmupSteps}<input type="number" value={warmupSteps} onChange={(e) => setWarmupSteps(Number(e.target.value) || 0)} /></label>
            <div className="custom-param-group-title custom-field-span-full">{t.monitoring}</div>
            <label className="left-controls custom-field-short">{t.monitoredMetric}
              <select value={monitoredMetrics} onChange={(e) => setMonitoredMetrics(e.target.value)}>
                {monitoredMetricOptions.map((x) => (
                  <option key={x} value={x}>
                    {x}
                  </option>
                ))}
              </select>
            </label>
            <label className="left-controls custom-field-short">{t.monitoredStrategy}
              <select value={monitoredStrategy} onChange={(e) => setMonitoredStrategy(e.target.value)}>
                <option value="max">max</option>
                <option value="min">min</option>
              </select>
            </label>
            <label className="left-controls custom-field-short">{t.patience}<input type="number" value={patience} onChange={(e) => setPatience(Number(e.target.value) || 1)} /></label>
            {isLora && (
              <>
                <label className="left-controls custom-field-short">{t.loraR}<input type="number" value={loraR} onChange={(e) => setLoraR(Number(e.target.value) || 1)} /></label>
                <label className="left-controls custom-field-short">{t.loraAlpha}<input type="number" value={loraAlpha} onChange={(e) => setLoraAlpha(Number(e.target.value) || 1)} /></label>
                <label className="left-controls custom-field-short">{t.loraDropout}<input type="number" step="0.01" value={loraDropout} onChange={(e) => setLoraDropout(Number(e.target.value) || 0)} /></label>
                <label className="left-controls custom-field-span-full">{t.loraTargetModules}<input value={loraTargetModules} onChange={(e) => setLoraTargetModules(e.target.value)} /></label>
              </>
            )}

            <div className="custom-field-span-full custom-wandb-row">
              <label className="left-controls custom-inline-check custom-check-toggle custom-wandb-toggle">
                <input type="checkbox" checked={wandbEnabled} onChange={(e) => setWandbEnabled(e.target.checked)} />
                <span className="custom-check-slider" aria-hidden="true" />
                <span className="custom-check-label">{t.enableWandb}</span>
              </label>
              {wandbEnabled && (
                <>
                  <label className="left-controls custom-wandb-field">{t.wandbProject}<input value={wandbProject} onChange={(e) => setWandbProject(e.target.value)} /></label>
                  <label className="left-controls custom-wandb-field">{t.wandbEntity}<input value={wandbEntity} onChange={(e) => setWandbEntity(e.target.value)} /></label>
                </>
              )}
            </div>
            </div></details>
            </div>

            <div className="custom-actions-inline-status">
              <div className="custom-row custom-actions">
                <button type="button" className="custom-btn-secondary" disabled={running || !meta || !formReady} onClick={() => void onPreviewCommand()}>{t.previewCommand}</button>
                <button type="button" className="custom-btn-primary" disabled={running || !meta || !formReady} onClick={() => void onStart()}>{t.startTraining}</button>

              </div>
            </div>
          </section>
          </fieldset>
          </aside>

        <div className="chat-panel right custom-model-output custom-bottom-right">
          <div className="training-monitor-heading"><h3 className="custom-output-panel-title custom-panel-title">{t.outputPanel}</h3>{jobNumber && <JobNumber number={jobNumber}/>}</div>
          <QueueState queue={queueStatus}/>
          {running && <button type="button" className="custom-btn-danger" disabled={!canCancel || Boolean(queueStatus?.cancel_requested)} onClick={() => void onAbort()}>{cancelling || queueStatus?.cancel_requested ? (lang === "zh" ? "正在取消…" : "Cancelling…") : (lang === "zh" ? "取消作业" : "Cancel job")}</button>}
          {visibleError && <div className="error-box">{visibleError}</div>}
          <div className="custom-inline-status-panel custom-inline-status-panel-compact">
            <details className="custom-preview-collapse custom-command-preview-collapse">
              <summary>{t.commandPreview}</summary>
              <pre className="custom-command custom-command-plain">
                <code>{commandPreview || t.clickPreview}</code>
              </pre>
            </details>
            <div className="custom-inline-status-title">{t.progress}</div>
            <div className="custom-progress-wrap">
              <div className="custom-progress-meta">
                <span>{statusText || t.statusIdle}</span>
                <span>{Math.round(progress * 100)}%</span>
              </div>
              <div className="custom-progress-track" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(progress * 100)}>
                <div className="custom-progress-fill" style={{ width: `${Math.max(0, Math.min(100, progress * 100))}%` }} />
              </div>
              <div className="custom-progress-brief">
                <span>{t.epochLabel}: {latestEpoch != null ? `${latestEpoch + 1}/${numEpochs}` : `-/${numEpochs}`}</span>
                <span>{t.stepLabel}: {stepText || "-"}</span>
                <span>{t.trainLossLabel}: {formatMetricValue(latestTrainLoss)}</span>
                <span>{t.valLossLabel}: {formatMetricValue(latestValLoss)}</span>
                <span>
                  {bestValMetric ? `${bestValMetric.key.toUpperCase()}: ${formatMetricValue(bestValMetric.value)}` : t.valMetricEmpty}
                </span>
              </div>
            </div>
          </div>
          <h3>{t.trainingCurves}</h3>
          {curveEpochs.length > 0 ? <div className="custom-chart-grid">
            <SimpleLineChart
              title={t.lossCurve}
              xAxisLabel={t.epoch}
              epochs={curveEpochs}
              series={[
                { name: t.trainLossSeries, values: trainLossSeries, color: "#3b82f6" },
                { name: t.valLossSeries, values: valLossSeries, color: "#14b8a6" }
              ]}
            />
            <SimpleLineChart
              title={t.validationMetrics}
              xAxisLabel={t.epoch}
              epochs={curveEpochs}
              series={validationChartSeries}
            />
          </div> : <div className="research-empty model-lab-chart-empty"><span>⌁</span><p>{t.trainingCurves}</p><small>{t.statusIdle}</small></div>}
          <h3>{t.testResults}</h3>
          <div className="custom-preview-block">
            {Object.keys(testMetrics).length > 0 ? (
              <div className="custom-table-wrap">
                <table className="custom-preview-table">
                  <thead>
                    <tr>
                      <th>{t.metricCol}</th>
                      <th>{t.valueCol}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(testMetrics).map(([k, v]) => (
                      <tr key={k}>
                        <td>{k.toUpperCase()}</td>
                        <td>{Number(v).toFixed(4)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p>{t.noTestMetrics}</p>
            )}
            {testCsvUrl && (
              <div className="custom-row custom-actions">
                <a className="custom-btn-secondary custom-link-btn" href={testCsvUrl}>
                  {t.downloadCsv}
                </a>
              </div>
            )}
          </div>
          <details className="model-lab-logs"><summary>{t.commandPreview === 'Command Preview' ? 'Execution logs' : '执行日志'}</summary><div className="custom-log-box">
            {logs.length ? logs.map((line, idx) => <div key={`${idx}-${line.slice(0, 20)}`}>{line}</div>) : t.noLogs}
          </div></details>
        </div>
        </section>
      </section>

    </div>
  );
}
