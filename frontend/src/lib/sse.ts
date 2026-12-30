import { browserUuid } from "./browserUuid";
import { readResponseError, submissionHint } from "./responseError";
import { quotaError } from "./onlineQuota";
export type SseEvent = { event: string; data: string; id?: string };
type EventHandler = (event: SseEvent) => void;

function redactAbsolutePath(detail: unknown): string {
  const text = typeof detail === "string" ? detail : String(detail || "");
  if (!text) return "";
  return text.replace(/\/(?:home|Users|tmp|var|opt|mnt|data)(?:\/[^\s'"]+)+/g, "<redacted-path>");
}

/** Parse one SSE frame without dropping whitespace or multiline data. */
export function parseSseFrame(frame: string): SseEvent | null {
  let event = "message", id: string | undefined;
  const data: string[] = [];
  for (const line of frame.split("\n")) {
    if (!line || line.startsWith(":")) continue;
    const colon = line.indexOf(":");
    const key = colon < 0 ? line : line.slice(0, colon);
    let value = colon < 0 ? "" : line.slice(colon + 1);
    if (value.startsWith(" ")) value = value.slice(1);
    if (key === "event") event = value;
    else if (key === "data") data.push(value);
    else if (key === "id" && !value.includes("\0")) id = value;
  }
  return data.length ? { event, data: data.join("\n"), id } : null;
}

class ResponseError extends Error {}

async function checkedResponse(response: Response) {
  const zh = globalThis.location?.pathname.startsWith("/zh/");
  if (!response.ok) {
    const message = await readResponseError(response, quotaError);
    throw new ResponseError(response.status >= 500
      ? (zh ? "服务暂时不可用，请稍后重试。" : "Server is temporarily unavailable. Please try again in a moment.")
      : redactAbsolutePath(message));
  }
  const mediaType = response.headers.get("Content-Type")?.split(";", 1)[0].trim().toLowerCase();
  if (!response.body || mediaType !== "text/event-stream") {
    await response.body?.cancel().catch(() => {});
    throw new ResponseError(submissionHint("stream"));
  }
  return response;
}

function reconnectDelay(ms: number, signal?: AbortSignal) {
  return new Promise<void>((resolve, reject) => {
    const abort = () => { clearTimeout(timer); reject(new DOMException("Aborted", "AbortError")); };
    const timer = setTimeout(() => { signal?.removeEventListener("abort", abort); resolve(); }, ms);
    if (signal?.aborted) abort(); else signal?.addEventListener("abort", abort, { once: true });
  });
}

async function streamSSE(url: string, body: unknown, onEvent: EventHandler, signal?: AbortSignal,
                         headers?: Record<string, string>, initialCursor = "", method: "GET" | "POST" = "POST") {
  const requestKey = browserUuid();
  let cursor = initialCursor, endpoint = url, runId = initialCursor.split(":")[0] || "", attempts = 0;
  let verb = method;
  // A transport failure before the response can retry the same idempotency
  // key. Once the server acknowledges the submission, only GET may resume it.
  let acknowledged = false;
  const managedSubmission = Boolean(body && typeof body === "object" && "execution" in body && body.execution);
  while (true) {
    if (signal?.aborted) throw new DOMException("Aborted", "AbortError");
    try {
      const response = await checkedResponse(await fetch(endpoint, {
        method: verb, signal,
        headers: { ...(verb === "POST" ? { "Content-Type": "application/json", "Idempotency-Key": requestKey } : {}),
                   ...(headers || {}), ...(cursor ? { "Last-Event-ID": cursor } : {}) },
        ...(verb === "POST" ? { body: JSON.stringify(body) } : {})
      }));
      if (verb === "POST") acknowledged = true;
      const returnedRun = response.headers.get("X-Run-ID");
      const resume = response.headers.get("X-Event-Stream");
      if (returnedRun) {
        if (runId && returnedRun !== runId) throw new ResponseError("The run changed while reconnecting.");
        runId = returnedRun;
        if (resume?.startsWith("/api/chat/sessions/")) { endpoint = resume; verb = "GET"; }
      }
      const reader = response.body!.getReader(), decoder = new TextDecoder();
      let buffer = "", receivedFrame = false;
      try {
        while (true) {
          const { value, done } = await reader.read();
          buffer += decoder.decode(value, { stream: !done });
          buffer = buffer.replace(/\r\n/g, "\n");
          const parts = buffer.split("\n\n"); buffer = parts.pop() || "";
          for (const part of parts) {
            const event = parseSseFrame(part);
            if (!event) continue;
            if (event.id) {
              const [identity, ordinal] = event.id.split(":");
              if (runId && identity !== runId) throw new ResponseError("Event belongs to another run.");
              if (cursor && identity === cursor.split(":")[0] && Number(ordinal) <= Number(cursor.split(":")[1])) continue;
              cursor = event.id;
            }
            receivedFrame = true;
            try {
              onEvent(event);
            } catch {
              // Invalid payloads and consumer failures are not disconnects.
              throw new ResponseError(submissionHint("stream"));
            }
            if (event.id) attempts = 0;
            if (event.event === "done") return;
          }
          if (done) break;
        }
      } finally { await reader.cancel().catch(() => {}); reader.releaseLock(); }
      if (!runId) {
        if (!receivedFrame) throw new ResponseError(submissionHint("stream"));
        return; // Legacy endpoints can finish at EOF after delivering events.
      }
      throw new TypeError("Event stream disconnected");
    } catch (error) {
      if (signal?.aborted || error instanceof ResponseError || (acknowledged && verb === "POST")
          || (!runId && !managedSubmission) || attempts >= 7) throw error;
      await reconnectDelay(Math.min(500 * 2 ** attempts++, 5000), signal);
    }
  }
}

export async function streamSSEFromPost(url: string, body: unknown, onEvent: EventHandler, signal?: AbortSignal, headers?: Record<string, string>) {
  return streamSSE(url, body, onEvent, signal, headers);
}

export async function streamSSEFromGet(url: string, onEvent: EventHandler, signal?: AbortSignal, headers?: Record<string, string>, after = "") {
  return streamSSE(url, undefined, onEvent, signal, headers, after, "GET");
}
