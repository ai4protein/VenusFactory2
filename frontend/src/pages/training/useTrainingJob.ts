import { useState } from "react";
import type { QueueStatus } from "../../components/QueueState";
import { previewTraining } from "../../lib/customModelApi";
import { jobFailure, useCustomJobRun } from "../../lib/useCustomJobRun";
import { useTrainingCopy } from "./trainingMessages";
import type { TrainingForm } from "./useTrainingForm";
import { emptyTrainingCurve, mergeTrainingCurve, withLogPoint, isTrainingMetricsPayload, parseEpochMetricLogLine } from "./trainingCurve";

export type TrainingJob = ReturnType<typeof useTrainingJob>;

export function useTrainingJob(form: TrainingForm) {
  const { lang, t } = useTrainingCopy();
  const { trainingArgs, formReady, trainingRuleError, setCommandPreview, setError } = form;
  const numEpochs = trainingArgs.num_epochs;
  const [queueStatus, setQueueStatus] = useState<QueueStatus>();
  const [jobNumber, setJobNumber] = useState("");
  const { run, running, canCancel, cancelling } = useCustomJobRun("training");
  const [statusText, setStatusText] = useState("");
  const [progress, setProgress] = useState(0);
  const [logs, setLogs] = useState<string[]>([]);
  const [curve, setCurve] = useState(emptyTrainingCurve);
  const [testMetrics, setTestMetrics] = useState<Record<string, number>>({});
  const [testCsvUrl, setTestCsvUrl] = useState("");

  function syncProgressToEpoch(epoch: number) {
    const totalEpochs = Number(numEpochs) || 0;
    if (totalEpochs <= 0) return;
    const p = Math.max(0, Math.min(0.98, (epoch + 1) / totalEpochs));
    setProgress((prev) => Math.max(prev, p));
    setStatusText(`Epoch ${epoch + 1}/${totalEpochs}`);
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
    setCurve(emptyTrainingCurve());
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
              setCurve(previous => withLogPoint(previous, parsed));
              syncProgressToEpoch(parsed.epoch);
            }
          }
          return;
        }
        if (evt.type === "training_metrics") {
          if (!isTrainingMetricsPayload(evt.data)) return;
          const snapshot = evt.data;
          setCurve(previous => mergeTrainingCurve(previous, snapshot));
          const latest = snapshot.epochs[snapshot.epochs.length - 1];
          if (Number.isFinite(latest)) syncProgressToEpoch(latest);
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
            setCurve(evt.data.training_metrics);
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

  return {
    running, cancelling, canCancel, statusText, queueStatus, jobNumber, progress, logs, curve, testMetrics,
    testCsvUrl, onPreviewCommand, onStart, onAbort
  };
}
