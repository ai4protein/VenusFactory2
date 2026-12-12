import type { Job } from './modelPlatform';

type Events = {
  read: (signal: AbortSignal) => Promise<Job>;
  update: (job: Job) => void;
  error: (message: string, permanent: boolean) => void;
};

export function jobRetryDelay(error: unknown, failures: number): number | null {
  const status = (error as { status?: number } | null)?.status;
  if (status && status >= 400 && status < 500 && ![408, 425, 429].includes(status)) return null;
  return Math.min(30000, 4000 * 2 ** failures);
}

// A control action owns the next update. Discard stale reads even if fetch already
// resolved and the response body is still being decoded when the action starts.
export function watchJob(events: Events) {
  let pending: AbortController | undefined;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let failures = 0;
  let disposed = false;
  let idleInBackground = false;
  function pause() {
    idleInBackground = false;
    clearTimeout(timer);
    pending?.abort();
  }
  function next(job: Job) {
    if (disposed) return;
    events.update(job);
    failures = 0;
    if (job.status === 'queued' || job.status === 'running') {
      idleInBackground = !!globalThis.document?.hidden;
      timer = setTimeout(read, idleInBackground ? 30000 : 1000);
    }
  }
  async function read() {
    if (disposed) return;
    pause();
    const request = new AbortController();
    pending = request;
    try {
      const job = await events.read(request.signal);
      if (!request.signal.aborted) next(job);
    } catch (error) {
      if (request.signal.aborted) return;
      const delay = jobRetryDelay(error, failures++);
      events.error((error as Error).message, delay === null);
      if (delay !== null) timer = setTimeout(read, delay);
    }
  }
  function visible() {
    if (idleInBackground && !document.hidden) void read();
  }
  globalThis.document?.addEventListener('visibilitychange', visible);
  void read();
  return {
    pause,
    resume: read,
    apply: next,
    stop() {
      disposed = true;
      pause();
      globalThis.document?.removeEventListener('visibilitychange', visible);
    },
  };
}
