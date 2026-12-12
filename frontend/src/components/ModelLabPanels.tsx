import type { ReactNode } from "react";
import type { Lang } from "../lib/i18n";
import type { ModelOption } from "../lib/customModelApi";

const labels = {
  en: {
    idle: "Idle", cancelling: "Cancelling…", preview: "Preview Command", command: "Command Preview",
    hint: "Click Preview Command to generate CLI command.", progress: "Progress", noLogs: "No logs yet.",
    collection: "Model collection", checkpoint: "Saved model", select: "Select model",
  },
  zh: {
    idle: "空闲", cancelling: "正在取消…", preview: "预览命令", command: "命令预览",
    hint: "点击「预览命令」生成 CLI 命令。", progress: "进度", noLogs: "暂无日志。",
    collection: "模型集合", checkpoint: "已保存的模型", select: "请选择模型",
  },
};

export function ModelLabHeader({ lang, title, subtitle, running, cancelling, statusText, readonlyMessage }: {
  lang: Lang; title: string; subtitle: string; running: boolean; cancelling: boolean;
  statusText: string; readonlyMessage?: string;
}) {
  const t = labels[lang];
  return <>
    <header className="chat-header">
      <div>
        <h2>{title}</h2>
        <p>{subtitle}</p>
      </div>
      {(running || cancelling || statusText) && <div role="status" className={`run-status-bar ${running ? "running" : "stopped"}`}>
        <span className="run-status-dot" />
        <span className="run-status-text">{cancelling ? t.cancelling : statusText || t.idle}</span>
      </div>}
    </header>
    {readonlyMessage && <div className="readonly-banner" role="status" aria-live="polite">{readonlyMessage}</div>}
  </>;
}

export function SavedModelPicker({ lang, folders, folder, onFolder, models, model, onModel }: {
  lang: Lang; folders: string[]; folder: string; onFolder: (value: string) => void;
  models: ModelOption[]; model: string; onModel: (value: string) => void;
}) {
  const t = labels[lang];
  return <section className="custom-section-card lab-model-card">
    <div className="lab-model-fields">
      <label className="lab-field">{t.collection}
        <select value={folder} onChange={e => onFolder(e.target.value)}>
          {folders.map(f => <option key={f} value={f}>{f}</option>)}
        </select>
      </label>
      <label className="lab-field">{t.checkpoint}
        <select value={model} onChange={e => onModel(e.target.value)}>
          <option value="">{t.select}</option>
          {models.map(m => <option key={m.path} value={m.path}>{m.label}</option>)}
        </select>
      </label>
    </div>
  </section>;
}

export function ModelLabActions({ lang, disabled, startLabel, onPreview, onStart, children }: {
  lang: Lang; disabled: boolean; startLabel: string; onPreview: () => void; onStart: () => void; children?: ReactNode;
}) {
  return <div className="custom-actions-inline-status">
    <div className="custom-row custom-actions">
      <button type="button" className="custom-btn-secondary" disabled={disabled} onClick={() => void onPreview()}>{labels[lang].preview}</button>
      <button type="button" className="custom-btn-primary" disabled={disabled} onClick={() => void onStart()}>{startLabel}</button>
      {children}
    </div>
  </div>;
}

export function ModelLabProgress({ lang, readonly, error, commandPreview, statusText, progress, children }: {
  lang: Lang; readonly: boolean; error: string; commandPreview: string; statusText: string; progress: number; children?: ReactNode;
}) {
  const t = labels[lang];
  const visibleError = readonly && /404|not found/i.test(error) ? "" : error;
  const percent = Math.round(progress * 100);
  return <>
    {visibleError && <div className="error-box">{visibleError}</div>}
    <div className="custom-inline-status-panel custom-inline-status-panel-compact">
      <details className="custom-preview-collapse custom-command-preview-collapse">
        <summary>{t.command}</summary>
        <pre className="custom-command custom-command-plain"><code>{commandPreview || t.hint}</code></pre>
      </details>
      <div className="custom-inline-status-title">{t.progress}</div>
      <div className="custom-progress-wrap">
        <div className="custom-progress-meta">
          <span>{statusText || t.idle}</span>
          <span>{percent}%</span>
        </div>
        <div className="custom-progress-track" role="progressbar" aria-label={t.progress} aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent}>
          <div className="custom-progress-fill" style={{ width: `${Math.max(0, Math.min(100, progress * 100))}%` }} />
        </div>
        {children}
      </div>
    </div>
  </>;
}

export function ModelLabLogs({ lang, logs }: { lang: Lang; logs: string[] }) {
  return <div className="custom-log-box">
    {logs.length ? logs.map((line, idx) => <div key={`${idx}-${line.slice(0, 20)}`}>{line}</div>) : labels[lang].noLogs}
  </div>;
}
