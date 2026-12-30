import { readResponseError } from './responseError';
import { ensureJobSession } from './jobSession';
import { computeQuotaError, COMPUTE_QUOTA_CHANGED } from './computeQuota';
import { platform, type Job } from './modelPlatform';
import type { QueueStatus } from '../components/QueueState';

export type JobSummary = {
  id: string; job_number: string; title: string; kind: string; created: number;
  status: string; progress?: number; queue?: QueueStatus; resource?: string;
  position?: number; cancel_requested?: boolean;
};
export type JobPage = { items: JobSummary[]; total: number; active: number; offset: number; limit: number };
export type JobFilters = { query: string; status: string; kind: string; offset: number };
export const isActiveJob = (job: Pick<JobSummary, 'status'>) => ['queued', 'running'].includes(job.status);
export const canRetryJob = (job: Pick<JobSummary, 'status'>) => ['failed', 'interrupted', 'cancelled'].includes(job.status);

export class JobHistoryError extends Error {
  constructor() { super('The job history response was incomplete.'); }
}

const count = (value: unknown): value is number =>
  typeof value === 'number' && Number.isSafeInteger(value) && value >= 0;
const record = (value: unknown): value is Record<string, unknown> =>
  value !== null && typeof value === 'object' && !Array.isArray(value);

function jobRow(value: unknown): value is JobSummary {
  if (!record(value) || typeof value.id !== 'string' || !value.id.trim()
      || typeof value.kind !== 'string' || !value.kind.trim()
      || typeof value.status !== 'string' || !value.status.trim()
      || typeof value.created !== 'number' || !Number.isFinite(new Date(value.created * 1000).getTime())) return false;
  if ([value.job_number, value.title, value.resource].some(field => field != null && typeof field !== 'string')) return false;
  if (value.position != null && !count(value.position)) return false;
  const queue = value.queue;
  return queue == null || (record(queue) && typeof queue.status === 'string'
    && (queue.position == null || count(queue.position)));
}

function checkedPage(value: unknown, offset: number): JobPage {
  // The active badge counts the entire workspace, even when a filter matches no jobs.
  if (!record(value) || !count(value.total) || !count(value.active)
      || value.offset !== offset || !count(value.limit) || value.limit < 1 || value.limit > 100
      || !Array.isArray(value.items) || !value.items.every(jobRow)
      || value.items.length !== Math.min(value.limit, Math.max(0, value.total - offset))
      || new Set(value.items.map(item => item.id)).size !== value.items.length) {
    throw new JobHistoryError();
  }
  return { items: value.items, total: value.total, active: value.active, limit: value.limit, offset };
}

export function jobClient(customTask?: string) {
  async function request<T>(path: string, options?: RequestInit): Promise<T> {
    if (!customTask) return platform<T>(path, options);
    await ensureJobSession('custom');
    const response = await fetch('/api/custom-model' + path, { credentials: 'same-origin', ...options });
    if (!response.ok) throw new Error(await readResponseError(response, computeQuotaError));
    const value = await response.json();
    if (options?.method === 'POST' && path.endsWith('/retry')) window.dispatchEvent(new Event(COMPUTE_QUOTA_CHANGED));
    return value as T;
  }
  return {
    list: (filters: JobFilters, signal?: AbortSignal) => request<unknown>('/job-history?' + new URLSearchParams({
      ...filters, offset: String(filters.offset), limit: '10', ...(customTask ? { task: customTask } : {}),
    }), { signal }).then(value => checkedPage(value, filters.offset)),
    get: (id: string) => request<Job>('/jobs/' + encodeURIComponent(id)),
    control: (id: string, action: 'cancel' | 'retry') => request<JobSummary>('/jobs/' + encodeURIComponent(id) + '/' + action, { method: 'POST' }),
  };
}
