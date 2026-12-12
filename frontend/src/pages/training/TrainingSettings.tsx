import { useMemo, type ReactNode } from "react";
import type { TrainingForm } from "./useTrainingForm";
import { DEFAULT_METRICS, taskDefaults } from "./trainingOptions";
import { useTrainingCopy } from "./trainingMessages";

type SettingsProps = {
  settings: TrainingForm["settings"];
  children: ReactNode;
};

function toggle(values: string[], item: string) {
  return values.includes(item) ? values.filter(value => value !== item) : [...values, item];
}

export function TrainingSettings({ settings, children }: SettingsProps) {
  const { lang, t } = useTrainingCopy();
  const {
    meta, emptySelectLabel, datasetDefaults, selectableColumns, trainingRuleError, options, setOptions,
    lockByDatasetConfig, showStructureSeq, showPdbDir, isStructurePlm
  } = settings;
  const {
    problem_type: problemType, num_labels: numLabels, metrics, sequence_column_name: sequenceColumn,
    label_column_name: labelColumn, training_method: trainingMethod, pooling_method: poolingMethod,
    batch_mode: batchMode, batch_size: batchSize, batch_token: batchToken, learning_rate:
    learningRate, num_epochs: numEpochs, max_seq_len: maxSeqLen, gradient_accumulation_steps:
    gradAccumulation, warmup_steps: warmupSteps, scheduler, output_model_name: outputModelName,
    wandb_enabled: wandbEnabled, wandb_project: wandbProject, wandb_entity: wandbEntity, patience,
    num_workers: numWorkers, max_grad_norm: maxGradNorm, structure_seq: structureSeq, pdb_dir:
    pdbDir, lora_r: loraR, lora_alpha: loraAlpha, lora_dropout: loraDropout, lora_target_modules:
    loraTargetModules, monitored_metrics: monitoredMetrics, monitored_strategy: monitoredStrategy
  } = options;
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
  const schedulerOptions = useMemo(() => {
    const base = ["linear", "cosine", "step"];
    return base.includes(scheduler) ? base : [...base, scheduler].filter(Boolean);
  }, [scheduler]);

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

  return (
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
          <select value={problemType} onChange={(e) => setOptions(taskDefaults(e.target.value))} disabled={lockByDatasetConfig}>
            {(meta?.problem_types || []).length === 0 && <option value="">{emptySelectLabel}</option>}
            {(meta?.problem_types || []).map((x) => <option key={x} value={x}>{problemLabel(x)}</option>)}
          </select>
        </label>
        <label className="left-controls custom-field-short">{t.numLabels}<input type="number" value={numLabels} onChange={(e) => setOptions({ num_labels: Number(e.target.value) || 1 })} disabled={lockByDatasetConfig} /></label>
        <label className="left-controls custom-field-short">{t.labelColumn}
          {selectableColumns.length > 0 && !lockByDatasetConfig ? (
            <select value={labelColumn} onChange={(e) => setOptions({ label_column_name: e.target.value })}>
              {selectableColumns.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          ) : (
            <input value={labelColumn} onChange={(e) => setOptions({ label_column_name: e.target.value })} disabled={lockByDatasetConfig} />
          )}
        </label>
        <label className="left-controls custom-field-short">{t.sequenceColumn}
          {selectableColumns.length > 0 && !lockByDatasetConfig ? (
            <select value={sequenceColumn} onChange={(e) => setOptions({ sequence_column_name: e.target.value })}>
              {selectableColumns.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          ) : (
            <input value={sequenceColumn} onChange={(e) => setOptions({ sequence_column_name: e.target.value })} disabled={lockByDatasetConfig} />
          )}
        </label>
        <details className="model-lab-advanced custom-field-span-full">
          <summary>{lang === "zh" ? "高级训练设置" : "Advanced training settings"}</summary>
          <div className="custom-advanced-grid">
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
                      onClick={() => setOptions({ metrics: toggle(metrics, item) })}
                      disabled={lockByDatasetConfig}
                    >
                      <span className="custom-multi-item-label">{item}</span>
                    </button>
                  );
                })}
              </div>
            </div>
            <label className="left-controls custom-field-short">{t.trainingMethod}
              <select value={trainingMethod} onChange={(e) => setOptions({ training_method: e.target.value })}>
                {(meta?.training_methods || []).length === 0 && <option value="">{emptySelectLabel}</option>}
                {(meta?.training_methods || []).map((x) => <option key={x} value={x}>{x}</option>)}
              </select>
            </label>
            <label className="left-controls custom-field-short">{t.pooling}
              <select value={poolingMethod} onChange={(e) => setOptions({ pooling_method: e.target.value })}>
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
                            onClick={() => setOptions({ structure_seq: toggle(structureSeq, item) })}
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
                  <label className="left-controls custom-field-short">{t.pdbFolder}<input value={pdbDir} onChange={(e) => setOptions({ pdb_dir: e.target.value })} disabled={lockByDatasetConfig && Boolean(datasetDefaults?.pdb_dir)} /></label>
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
              <select value={batchMode} onChange={(e) => setOptions({ batch_mode: e.target.value as "Batch Size Mode" | "Batch Token Mode" })}>
                <option value="Batch Size Mode">{t.batchSizeMode}</option>
                <option value="Batch Token Mode">{t.batchTokenMode}</option>
              </select>
            </label>
            {batchMode === "Batch Size Mode" ? (
              <label className="left-controls custom-field-short">{t.batchSize}<input type="number" value={batchSize} onChange={(e) => setOptions({ batch_size: Number(e.target.value) || 1 })} /></label>
            ) : (
              <label className="left-controls custom-field-short">{t.batchToken}<input type="number" value={batchToken} onChange={(e) => setOptions({ batch_token: Number(e.target.value) || 1000 })} /></label>
            )}
            <label className="left-controls custom-field-short">{t.scheduler}
              <select value={scheduler} onChange={(e) => setOptions({ scheduler: e.target.value })}>
                {schedulerOptions.map((x) => (
                  <option key={x} value={x}>
                    {x}
                  </option>
                ))}
              </select>
            </label>
            <label className="left-controls custom-field-short">{t.learningRate}<input type="number" step="0.0001" value={learningRate} onChange={(e) => setOptions({ learning_rate: Number(e.target.value) || 0 })} /></label>
            <label className="left-controls custom-field-short">{t.epochs}<input type="number" value={numEpochs} onChange={(e) => setOptions({ num_epochs: Number(e.target.value) || 1 })} /></label>
            <label className="left-controls custom-field-short">{t.maxSeqLen}<input type="number" value={maxSeqLen} onChange={(e) => setOptions({ max_seq_len: Number(e.target.value) || 1 })} /></label>
            <label className="left-controls custom-field-short">{t.outputName}<input value={outputModelName} onChange={e => setOptions({ output_model_name: e.target.value })}/></label>
            <label className="left-controls custom-field-short">{t.gradAccum}<input type="number" value={gradAccumulation} onChange={(e) => setOptions({ gradient_accumulation_steps: Number(e.target.value) || 1 })} /></label>
            <label className="left-controls custom-field-short">{t.maxGradNorm}<input type="number" value={maxGradNorm} onChange={(e) => setOptions({ max_grad_norm: Number(e.target.value) })} /></label>
            <label className="left-controls custom-field-short">{t.numWorkers}<input type="number" value={numWorkers} onChange={(e) => setOptions({ num_workers: Number(e.target.value) || 0 })} /></label>
            <label className="left-controls custom-field-short">{t.warmupSteps}<input type="number" value={warmupSteps} onChange={(e) => setOptions({ warmup_steps: Number(e.target.value) || 0 })} /></label>
            <div className="custom-param-group-title custom-field-span-full">{t.monitoring}</div>
            <label className="left-controls custom-field-short">{t.monitoredMetric}
              <select value={monitoredMetrics} onChange={(e) => setOptions({ monitored_metrics: e.target.value })}>
                {monitoredMetricOptions.map((x) => (
                  <option key={x} value={x}>
                    {x}
                  </option>
                ))}
              </select>
            </label>
            <label className="left-controls custom-field-short">{t.monitoredStrategy}
              <select value={monitoredStrategy} onChange={(e) => setOptions({ monitored_strategy: e.target.value })}>
                <option value="max">max</option>
                <option value="min">min</option>
              </select>
            </label>
            <label className="left-controls custom-field-short">{t.patience}<input type="number" value={patience} onChange={(e) => setOptions({ patience: Number(e.target.value) || 1 })} /></label>
            {isLora && (
              <>
                <label className="left-controls custom-field-short">{t.loraR}<input type="number" value={loraR} onChange={(e) => setOptions({ lora_r: Number(e.target.value) || 1 })} /></label>
                <label className="left-controls custom-field-short">{t.loraAlpha}<input type="number" value={loraAlpha} onChange={(e) => setOptions({ lora_alpha: Number(e.target.value) || 1 })} /></label>
                <label className="left-controls custom-field-short">{t.loraDropout}<input type="number" step="0.01" value={loraDropout} onChange={(e) => setOptions({ lora_dropout: Number(e.target.value) || 0 })} /></label>
                <label className="left-controls custom-field-span-full">{t.loraTargetModules}<input value={loraTargetModules} onChange={(e) => setOptions({ lora_target_modules: e.target.value })} /></label>
              </>
            )}

            <div className="custom-field-span-full custom-wandb-row">
              <label className="left-controls custom-inline-check custom-check-toggle custom-wandb-toggle">
                <input type="checkbox" checked={wandbEnabled} onChange={(e) => setOptions({ wandb_enabled: e.target.checked })} />
                <span className="custom-check-slider" aria-hidden="true" />
                <span className="custom-check-label">{t.enableWandb}</span>
              </label>
              {wandbEnabled && (
                <>
                  <label className="left-controls custom-wandb-field">{t.wandbProject}<input value={wandbProject} onChange={(e) => setOptions({ wandb_project: e.target.value })} /></label>
                  <label className="left-controls custom-wandb-field">{t.wandbEntity}<input value={wandbEntity} onChange={(e) => setOptions({ wandb_entity: e.target.value })} /></label>
                </>
              )}
            </div>
          </div>
        </details>
      </div>
      {children}
    </section>
  );
}
