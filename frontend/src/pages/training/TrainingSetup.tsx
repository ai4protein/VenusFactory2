import { ModelLabDataSource, ModelLabFileInput } from "../../components/ModelLabSetup";
import { SegmentedSwitch } from "../../components/SegmentedSwitch";
import { useTrainingCopy } from "./trainingMessages";
import type { TrainingForm } from "./useTrainingForm";

interface TrainingSetupProps {
  setup: TrainingForm["setup"];
  workspaceEnabled: boolean;
  disabled: boolean;
}

export function TrainingSetup({ setup, workspaceEnabled, disabled }: TrainingSetupProps) {
  const { lang, t } = useTrainingCopy();
  const {
    meta, emptySelectLabel, trainingMode, setTrainingMode, selectedFolder, setSelectedFolder, folderOptions,
    selectedModelPath, setSelectedModelPath, modelOptions, plmModel, setPlmModel, plmModelKeys, outputDir, setOutputDir,
    datasetSelection, setDatasetSelection, customDataSourceMode, setCustomDataSourceMode, onPreviewDataset,
    previewLoading, dataReady, datasetConfig, setDatasetConfig, datasetConfigKeys, datasetCustom, setDatasetCustom,
    trainFile, validFile, testFile, rejectedFiles, onUploadDatasetFile, selectSplit, onUseDatasetExample
  } = setup;

  function splitField(kind: "train" | "valid" | "test", label: string, value: string) {
    return (
      <ModelLabFileInput
        label={label} value={value} rejectedName={rejectedFiles[kind]} workspaceEnabled={workspaceEnabled}
        disabled={disabled} onUpload={file => void onUploadDatasetFile(file, kind)}
        onPick={path => selectSplit(kind, path)} onExample={() => void onUseDatasetExample(kind)}
        onClear={() => selectSplit(kind, "")}
      />
    );
  }

  return (
    <div className="lab-setup-stack">
      <section className="custom-section-card lab-model-card">
        <div className="lab-card-heading">
          <h3>{t.trainingMode}</h3>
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
                  {plmModelKeys.map(k => {
                    const unavailable = Boolean(meta?.online_training && !meta?.training_plm_models?.[k]);
                    return (
                      <option key={k} value={k} disabled={unavailable}>
                        {k}{unavailable ? (lang === "zh" ? " · 本地运行" : " · Local only") : ""}
                      </option>
                    );
                  })}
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
            {splitField("train", t.trainLabel, trainFile)}
            <p className="lab-data-hint">{lang === "zh" ? "表格需包含蛋白序列和测量值。单表按相同序列分组，约 80/10/10 划分训练、验证和测试集。" : "Include protein sequences and measurements. A single table is split approximately 80/10/10 for training, validation and testing, keeping identical sequences together."}</p>
            <details className="lab-optional-splits">
              <summary>{lang === "zh" ? "单独提供验证集与测试集（可选）" : "Separate validation and test data (optional)"}</summary>
              <div className="lab-split-files">
                {splitField("valid", t.validLabel, validFile)}
                {splitField("test", t.testLabel, testFile)}
              </div>
            </details>
          </>
        )}
      </ModelLabDataSource>
    </div>
  );
}
