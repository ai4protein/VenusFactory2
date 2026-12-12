import { useMemo } from "react";
import { ModelLabProgress, ModelLabLogs } from "../../components/ModelLabPanels";
import { QueueState } from "../../components/QueueState";
import { JobNumber } from "../../components/JobNumber";
import type { TrainingJob } from "./useTrainingJob";
import { useTrainingCopy } from "./trainingMessages";

const METRIC_COLORS = ["#4f77b3", "#4e9d76", "#b57a42", "#8b63a8", "#af4f6f", "#7a7a7a", "#2f8fdd", "#b07a1f"];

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

interface TrainingMonitorProps {
  job: TrainingJob;
  metrics: string[];
  numEpochs: number;
  readonly: boolean;
  error: string;
  commandPreview: string;
}

export function TrainingMonitor({ job, metrics, numEpochs, readonly, error, commandPreview }: TrainingMonitorProps) {
  const { lang, t } = useTrainingCopy();
  const { running, cancelling, canCancel, statusText, queueStatus, jobNumber, progress, logs,
    testMetrics, testCsvUrl, onAbort } = job;
  const { epochs: curveEpochs, train_loss: trainLossSeries, val_loss: valLossSeries, val_metrics: valMetricSeries } = job.curve;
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

  return (
    <div className="chat-panel right custom-model-output custom-bottom-right">
      <div className="training-monitor-heading"><h3 className="custom-output-panel-title custom-panel-title">{t.outputPanel}</h3>{jobNumber && <JobNumber number={jobNumber}/>}</div>
      <QueueState queue={queueStatus}/>
      {running && <button type="button" className="custom-btn-danger" disabled={!canCancel || Boolean(queueStatus?.cancel_requested)} onClick={() => void onAbort()}>{cancelling || queueStatus?.cancel_requested ? (lang === "zh" ? "正在取消…" : "Cancelling…") : (lang === "zh" ? "取消作业" : "Cancel job")}</button>}
      <ModelLabProgress lang={lang} readonly={readonly} error={error} commandPreview={commandPreview}
        statusText={statusText} progress={progress}>
        <div className="custom-progress-brief">
          <span>{t.epochLabel}: {latestEpoch != null ? `${latestEpoch + 1}/${numEpochs}` : `-/${numEpochs}`}</span>
          <span>{t.stepLabel}: {stepText || "-"}</span>
          <span>{t.trainLossLabel}: {formatMetricValue(latestTrainLoss)}</span>
          <span>{t.valLossLabel}: {formatMetricValue(latestValLoss)}</span>
          <span>
            {bestValMetric ? `${bestValMetric.key.toUpperCase()}: ${formatMetricValue(bestValMetric.value)}` : t.valMetricEmpty}
          </span>
        </div>
      </ModelLabProgress>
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
      <details className="model-lab-logs">
        <summary>{lang === "zh" ? "执行日志" : "Execution logs"}</summary>
        <ModelLabLogs lang={lang} logs={logs} />
      </details>
    </div>
  );
}
