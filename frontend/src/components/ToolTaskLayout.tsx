import type { ReactNode } from "react";
import { PageFooter } from "./PageFooter";
import { useLang } from "../lib/i18n";

type ToolTaskLayoutProps = {
  variant: "quick" | "advanced";
  title: string;
  subtitle: string;
  running: boolean;
  progress?: number;
  progressMessage?: string;
  left: ReactNode;
  right: ReactNode;
};

const STRINGS = {
  en: { running: "Task Running", idle: "Ready", progress: "Progress", runningLabel: "Running..." },
  zh: { running: "任务运行中", idle: "就绪", progress: "进度", runningLabel: "运行中…" }
};

export function ToolTaskLayout(props: ToolTaskLayoutProps) {
  const t = useLang().t(STRINGS);
  const layout = props.variant === "quick" ? "quick-tools-v2" : "advanced-tools";
  const percent = Math.round(Math.max(0, Math.min(1, props.progress ?? 0)) * 100);
  return (
    <div className={`${layout}-page`}>
      <header className="chat-header">
        <div>
          <h2>{props.title}</h2>
          <p>{props.subtitle}</p>
        </div>
        <div className={`run-status-bar ${props.running ? "running" : "stopped"}`}>
          <span className="run-status-dot" />
          <span className="run-status-text">{props.running ? t.running : t.idle}</span>
        </div>
      </header>

      <section className={`${layout}-grid`}>
        <aside className={`chat-panel left ${layout}-left`}>{props.left}</aside>
        <section className={`chat-panel center ${layout}-right`}>{props.right}</section>
      </section>
      {props.running && (
        <section className="chat-panel custom-section-card">
          <h3>{t.progress}</h3>
          <div className="custom-progress-wrap">
            <div className="custom-progress-meta">
              <span>{props.progressMessage || t.runningLabel}</span>
              <span>{percent}%</span>
            </div>
            <div
              className="custom-progress-track"
              role="progressbar"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={percent}
            >
              <div
                className="custom-progress-fill"
                style={{ width: `${percent}%` }}
              />
            </div>
          </div>
        </section>
      )}
      <PageFooter />
    </div>
  );
}
