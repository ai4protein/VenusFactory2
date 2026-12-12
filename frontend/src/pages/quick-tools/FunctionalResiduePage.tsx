import { useToolFileSelection } from "../../lib/useToolFileSelection";
import { useEffect, useState } from "react";
import {
  fetchQuickToolsMeta,
  loadQuickToolDefaultExample,
  normalizePastedFastaForDisplay,
  requestQuickToolAiSummary,
  runFunctionalResidueToolStream,
  type QuickToolsMeta,
  validateFastaWithHeader,
  uploadQuickToolFile,
  uploadSequenceAsFasta
} from "../../lib/quickToolsApi";
import { ToolTaskLayout } from "../../components/ToolTaskLayout";
import { QuickToolResultPanel } from "./QuickToolResultPanel";
import { WorkspaceFilePicker } from "../../components/WorkspaceFilePicker";
import { useLang } from "../../lib/i18n";
import { useDocumentMeta } from "../../lib/useDocumentMeta";
import { COMMON_STRINGS } from "../../lib/commonStrings";

const STRINGS = {
  en: {
    ...COMMON_STRINGS.en,
    title: "Functional Residue",
    subtitle: "Predict residue-level functional sites from FASTA sequences.",
    selectTask: "Select Task",
    pasteFasta: "Paste FASTA/sequence",
    onlineFastaLimit: (n: number) => `Online mode supports up to ${n} FASTA sequences per run.`,
    pleaseProvideFasta: "Please upload a FASTA file or paste sequence.",
    resultTitle: "Functional Residue Result"
  },
  zh: {
    ...COMMON_STRINGS.zh,
    title: "功能残基",
    subtitle: "基于 FASTA 序列预测残基级功能位点。",
    selectTask: "选择任务",
    pasteFasta: "粘贴 FASTA / 序列",
    onlineFastaLimit: (n: number) => `在线模式每次运行最多支持 ${n} 条 FASTA 序列。`,
    pleaseProvideFasta: "请上传 FASTA 文件或粘贴序列。",
    resultTitle: "功能残基预测结果"
  }
};

const DEFAULT_META: QuickToolsMeta = {
  dataset_mapping_zero_shot: [],
  model_mapping_zero_shot: [],
  dataset_mapping_function: [],
  residue_mapping_function: ["Activity Site"],
  protein_properties_function: [],
  llm_models: []
};

type FunctionalResiduePageProps = {
  workspaceEnabled?: boolean;
};

export function FunctionalResiduePage({ workspaceEnabled = false }: FunctionalResiduePageProps) {
  const t = useLang().t(STRINGS);
  useDocumentMeta({ title: `${t.title} — VenusFactory2`, description: t.subtitle });
  const [meta, setMeta] = useState<QuickToolsMeta>(DEFAULT_META);
  const [task, setTask] = useState(DEFAULT_META.residue_mapping_function[0]);
  const [sequence, setSequence] = useState("");
  const [uploadedPath, setUploadedPath] = useState("");
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [resultPayload, setResultPayload] = useState<Record<string, unknown> | null>(null);
  const [aiSummary, setAiSummary] = useState("");
  const [enableAi, setEnableAi] = useState(false);
  const [llmProvider, setLlmProvider] = useState("");
  const [progress, setProgress] = useState(0);
  const [progressMessage, setProgressMessage] = useState("");

  useEffect(() => {
    void (async () => {
      const loaded = await fetchQuickToolsMeta();
      setMeta(loaded);
      if (loaded.residue_mapping_function.length > 0) setTask(loaded.residue_mapping_function[0]);
      if (loaded.llm_models.length > 0) setLlmProvider(loaded.llm_models[0]);
    })();
  }, []);

  const { preparingInput, onUpload, onUseExample } = useToolFileSelection({
    clear: () => { setUploadedPath(""); setSequence(""); },
    setError, uploadError: t.uploadFailed, exampleError: t.loadExampleFailed,
    upload: async file => {
      validateFastaWithHeader(await file.text());
      const data = await uploadQuickToolFile(file);
      setUploadedPath(data.file_path);
      const content = await file.text();
      setSequence(normalizePastedFastaForDisplay(content));
    },
    example: async () => {
      const data = await loadQuickToolDefaultExample("fasta");
      setUploadedPath(data.file_path);
      setSequence(data.content || "");
    },
  });

  async function resolveFastaFile(): Promise<string> {
    if (uploadedPath) return uploadedPath;
    if (sequence.trim()) {
      const uploaded = await uploadSequenceAsFasta(sequence);
      setUploadedPath(uploaded.file_path);
      return uploaded.file_path;
    }
    throw new Error(t.pleaseProvideFasta);
  }

  async function onRun() {
    if (running || preparingInput || (!uploadedPath && !sequence.trim())) return;
    setError("");
    setAiSummary("");
    setRunning(true);
    setProgress(0);
    setProgressMessage(t.preparingTask);
    try {
      const fastaPath = await resolveFastaFile();
      const payload = await runFunctionalResidueToolStream({ fastaFile: fastaPath, task }, (evt) => {
        setProgress(evt.progress);
        setProgressMessage(evt.message);
      });
      setResultPayload(payload);
      setProgress(1);
      setProgressMessage(t.predictionDone);
      if (enableAi) {
        const ai = await requestQuickToolAiSummary({
          tool: "residue",
          task,
          provider: llmProvider,
          userApiKey: "",
          resultPayload: payload
        });
        setAiSummary(ai.summary);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : t.runFailed);
    } finally {
      setRunning(false);
    }
  }

  return (
    <ToolTaskLayout
      variant="quick"
      title={t.title}
      subtitle={t.subtitle}
      running={running}
      progress={progress}
      progressMessage={progressMessage || t.idle}
      left={
        <>
          <section className="custom-section-card">
            <h3>{t.taskConfig}</h3>
            <label className="left-controls">
              {t.selectTask}
              <select value={task} onChange={(e) => setTask(e.target.value)}>
                {meta.residue_mapping_function.map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            </label>
          </section>

          <section className="custom-section-card">
            <h3>{t.dataInput}</h3>
            <label className="left-controls">
              {t.pasteFasta}
              <textarea
                rows={7}
                value={sequence}
                disabled={running || preparingInput}
                onChange={(e) => { setUploadedPath(""); setSequence(e.target.value); }}
                placeholder={t.pasteSeqPlaceholder}
              />
            </label>
            {meta.online_limit_enabled && (
              <p className="quick-ai-note">
                {t.onlineFastaLimit(meta.online_fasta_limit ?? 50)}
              </p>
            )}
            <div className="custom-file-example-row upload-source-stack">
              <div className="file-source-inline">
                <label className="left-controls custom-file-picker-field">
                  {t.selectFile}
                  <input type="file" accept=".fasta,.fa" disabled={running || preparingInput} onChange={onUpload} />
                </label>
                <WorkspaceFilePicker
                  workspaceEnabled={workspaceEnabled}
                  disabled={running || preparingInput}
                  acceptedCategories={["sequence"]}
                  buttonLabel={t.fromWorkspace}
                  onPick={(picked) => {
                    const selected = picked[0];
                    if (!selected) return;
                    setUploadedPath(selected.storage_path);
                    setSequence("");
                  }}
                />
              </div>
              <button type="button" className="custom-btn-secondary" disabled={running || preparingInput} onClick={() => void onUseExample()}>
                {t.useExampleFasta}
              </button>
            </div>
            {uploadedPath && <div className="report-preview">{t.uploaded} {uploadedPath}</div>}
          </section>

          <section className="custom-section-card quick-ai-section">
            <h3>{t.aiExpert}</h3>
            <label className="quick-ai-toggle">
              <input type="checkbox" checked={enableAi} onChange={(e) => setEnableAi(e.target.checked)} />
              <span className="quick-ai-toggle-box" />
              <span className="quick-ai-toggle-text">{t.enableAi}</span>
              <span className={`quick-ai-pill ${enableAi ? "active" : ""}`}>{enableAi ? t.enabled : t.disabled}</span>
            </label>
            <p className="quick-ai-note">{enableAi ? t.aiOn : t.aiOff}</p>
            {enableAi && (
              <div className="quick-ai-fields">
                <label className="left-controls">
                  {t.llmProvider}
                  <select value={llmProvider} onChange={(e) => setLlmProvider(e.target.value)}>
                    {meta.llm_models.map((item) => (
                      <option key={item} value={item}>
                        {item}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
            )}
          </section>

          <button type="button" className="custom-btn-primary" onClick={() => void onRun()} disabled={running || preparingInput || (!uploadedPath && !sequence.trim())}>
            {running ? t.runningBtn : t.startPrediction}
          </button>
        </>
      }
      right={
        <QuickToolResultPanel
          title={t.resultTitle}
          resultPayload={resultPayload}
          aiSummary={aiSummary}
          error={error}
          tableMode="functional-residue"
        />
      }
    />
  );
}
