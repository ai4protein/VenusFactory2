import { notifyJobs } from './jobUpdates';
import { validateUploads } from "./uploadLimits";
import { ensureJobSession } from './jobSession';
import { computeQuotaError, COMPUTE_QUOTA_CHANGED } from './computeQuota';
import type { QueueStatus } from '../components/QueueState';
import { streamSSEFromPost } from "./sse";

export type CustomModelMeta = {
  plm_models: Record<string, string>;
  training_plm_models?: Record<string, string>;
  online_training?: boolean;
  dataset_configs: Record<string, string>;
  training_methods: string[];
  pooling_methods: string[];
  problem_types: string[];
  metrics_options: string[];
  structure_seq_options: string[];
};

export type DatasetPreviewResult = {
  dataset_name: string;
  stats: { train: number; validation: number; test: number };
  preview: { columns: string[]; rows: Record<string, string>[] };
  column_options?: string[];
};

export type ModelOption = { label: string; path: string };
export type DatasetConfigDefaults = {
  problem_type?: string;
  num_labels?: number;
  metrics?: string[];
  sequence_column_name?: string;
  label_column_name?: string;
  structure_seq?: string[];
  pdb_dir?: string;
};
export type UploadedDatasetFile = {
  file_path: string;
  name: string;
  suffix: string;
  columns: string[];
  run_id?: string;
};

export type StreamEventPayload =
  | { type: "queue"; data: QueueStatus }
  | { type: "start"; data: { run_id: string; job_number?: string; title?: string; command: string; task: string } }
  | { type: "progress"; data: { progress: number; message: string } }
  | { type: "log"; data: { line: string } }
  | { type: "training_metrics"; data: { epochs: number[]; train_loss: Array<number | null>; val_loss: Array<number | null>; val_metrics: Record<string, Array<number | null>> } }
  | { type: "test_results"; data: { metrics: Record<string, number>; csv_download_url?: string } }
  | {
      type: "done";
      data: {
        success: boolean;
        aborted: boolean;
        message: string;
        run_id: string;
        final_progress?: number;
        csv_download_url?: string;
        test_metrics?: Record<string, number>;
        training_metrics?: {
          epochs: number[];
          train_loss: Array<number | null>;
          val_loss: Array<number | null>;
          val_metrics: Record<string, Array<number | null>>;
        };
      };
    }
  | { type: "error"; data: { message: string } };

async function requestJSON<T>(url: string, init?: RequestInit): Promise<T> {
  await ensureJobSession('custom');
  const res = await fetch(url, init);
  if (!res.ok) {
    const text = await res.text();
    let message = text;
    try { const body = JSON.parse(text); message = computeQuotaError(body) || (typeof body.detail === "string" ? body.detail : body.detail?.message || body.message || text); } catch { /* Plain text response. */ }
    throw new Error(message || `Request failed (${res.status})`);
  }
  if (init?.method === 'POST' && /\/(predict|evaluation)\/start$/.test(url)) window.dispatchEvent(new Event(COMPUTE_QUOTA_CHANGED));
  return (await res.json()) as T;
}

export async function fetchCustomModelMeta() {
  return requestJSON<CustomModelMeta>("/api/custom-model/meta");
}

export async function fetchModelFolders(root = "ckpt") {
  return requestJSON<{ folders: string[] }>(`/api/custom-model/models/folders?root=${encodeURIComponent(root)}`);
}

export async function fetchModelsInFolder(folder: string) {
  return requestJSON<{ models: ModelOption[] }>(`/api/custom-model/models?folder=${encodeURIComponent(folder)}`);
}

export async function fetchModelConfig(modelPath: string) {
  return requestJSON<{ config: Record<string, unknown> }>(
    `/api/custom-model/models/config?model_path=${encodeURIComponent(modelPath)}`
  );
}

export async function previewDataset(payload: {
  dataset_selection: "Custom" | "Pre-defined";
  dataset_config?: string;
  dataset_custom?: string;
  train_file?: string;
  valid_file?: string;
  test_file?: string;
  training?: boolean;
  sequence_column_name?: string;
  label_column_name?: string;
  problem_type?: string;
}) {
  return requestJSON<DatasetPreviewResult>("/api/custom-model/dataset/preview", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });
}

export async function uploadCustomModelDatasetFile(file: File) {
  await validateUploads([file]);
  const form = new FormData();
  form.append("file", file);
  await ensureJobSession('custom');
  const res = await fetch("/api/custom-model/upload", {
    method: "POST",
    body: form
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `Upload failed (${res.status})`);
  }
  return (await res.json()) as UploadedDatasetFile;
}

export async function uploadCustomModelPredictBatchFile(file: File) {
  await validateUploads([file]);
  const form = new FormData();
  form.append("file", file);
  await ensureJobSession('custom');
  const res = await fetch("/api/custom-model/predict/upload", {
    method: "POST",
    body: form
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `Upload failed (${res.status})`);
  }
  return (await res.json()) as UploadedDatasetFile;
}

export async function uploadCustomModelPredictBatchText(text: string, filename = "batch_input.fasta") {
  return requestJSON<UploadedDatasetFile>("/api/custom-model/predict/text-upload", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, filename })
  });
}

export async function fetchDatasetConfigDefaults(datasetConfig: string) {
  return requestJSON<DatasetConfigDefaults>(
    `/api/custom-model/dataset/config-values?dataset_config=${encodeURIComponent(datasetConfig)}`
  );
}

export async function previewTraining(args: Record<string, unknown>) {
  return requestJSON<{ command: string; args: Record<string, unknown> }>("/api/custom-model/training/preview", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ args })
  });
}

export async function previewEvaluation(args: Record<string, unknown>) {
  return requestJSON<{ command: string; args: Record<string, unknown> }>("/api/custom-model/evaluation/preview", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ args })
  });
}

export async function previewPredict(args: Record<string, unknown>) {
  return requestJSON<{ command: string; args: Record<string, unknown> }>("/api/custom-model/predict/preview", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ args })
  });
}

function parseEventData(data: string) {
  if (!data) return {};
  try {
    return JSON.parse(data) as Record<string, unknown>;
  } catch {
    return { raw: data };
  }
}

export type CustomJobTask = "training" | "evaluation" | "predict";
export type CustomJobPhase = "idle" | "submitting" | "running" | "cancelling";
export class CustomJobUpdatesInterrupted extends Error {}
type OnJobEvent = (event: StreamEventPayload) => void;

const jobEvents = new Set(["start", "queue", "progress", "log", "training_metrics", "test_results", "error", "done"]);

async function streamCustomJob(url: string, body: object, onEvent: OnJobEvent, signal?: AbortSignal) {
  await ensureJobSession("custom");
  await streamSSEFromPost(url, body, ({ event, data }) => {
    if (signal?.aborted || !jobEvents.has(event)) return;
    if (["start", "done", "error"].includes(event)) notifyJobs("custom");
    onEvent({ type: event, data: parseEventData(data) } as StreamEventPayload);
  }, signal);
}

export function createCustomJobRun(task: CustomJobTask, setPhase: (phase: CustomJobPhase) => void) {
  let current: { subscription: AbortController; id: string; cancelling: boolean } | undefined;
  const base = "/api/custom-model/" + task;

  return {
    get busy() { return Boolean(current); },

    async start(args: Record<string, unknown> | (() => Promise<Record<string, unknown>>), onEvent: OnJobEvent) {
      if (current) return;
      const run = { subscription: new AbortController(), id: "", cancelling: false };
      current = run;
      setPhase("submitting");
      try {
        const input = typeof args === "function" ? await args() : args;
        if (current !== run) return;
        let finished = false;
        await streamCustomJob(base + "/start", { args: input }, event => {
          if (current !== run) return;
          if (event.type === "start") {
            if (run.id || !event.data.run_id) return;
            run.id = event.data.run_id;
            setPhase("running");
          } else if (event.type === "done") {
            if (run.id && event.data.run_id !== run.id) throw new Error("Job response ID changed.");
            finished = true;
          }
          onEvent(event);
        }, run.subscription.signal);
        if (!finished && current === run) throw new CustomJobUpdatesInterrupted();
      } catch (error) {
        if (current !== run) return;
        if (run.id || error instanceof CustomJobUpdatesInterrupted) throw new CustomJobUpdatesInterrupted();
        throw error;
      } finally {
        if (current === run) {
          current = undefined;
          setPhase("idle");
        }
      }
    },

    async cancel() {
      const run = current;
      if (!run?.id || run.cancelling) return;
      run.cancelling = true;
      setPhase("cancelling");
      try {
        await requestJSON(base + "/abort?job_id=" + encodeURIComponent(run.id), { method: "POST" });
      } catch (error) {
        if (current !== run) return;
        run.cancelling = false;
        setPhase("running");
        throw error;
      }
    },

    detach() {
      current?.subscription.abort();
      current = undefined;
    }
  };
}

export function watchCustomJob(id: string, onEvent: OnJobEvent, signal?: AbortSignal) {
  return streamCustomJob("/api/custom-model/jobs/" + encodeURIComponent(id) + "/stream", {}, onEvent, signal);
}

export function buildArtifactDownloadUrl(path: string) {
  return `/api/custom-model/artifacts/download?path=${encodeURIComponent(path)}`;
}
