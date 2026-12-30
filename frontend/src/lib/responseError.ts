const isChinese = () => globalThis.location?.pathname.startsWith("/zh/");

const submissionHints = {
  provider: {
    en: "The model provider is rate limiting requests. Try again shortly. Your allowance is unchanged.",
    zh: "模型服务正在限流，请稍后重试。本次未扣减对话额度。",
  },
  origin: {
    en: "Could not verify this page’s origin. Open the workspace directly and try again.",
    zh: "无法验证此页面的来源。请直接打开本站工作区后重试。",
  },
  stream: {
    en: "Live updates were unavailable. Check your job or conversation history before submitting again.",
    zh: "未收到实时更新。请先查看任务或对话记录，再决定是否重新提交。",
  },
} as const;

export function submissionHint(kind: keyof typeof submissionHints): string {
  return submissionHints[kind][isChinese() ? "zh" : "en"];
}

export function isSubmissionHint(message: string): boolean {
  return Object.values(submissionHints).some(({ en, zh }) => message === en || message === zh);
}

// Keep the status independent of the localized or server-provided message.
export class HttpResponseError extends Error {
  readonly status: number;
  constructor(status: number, message: string) {
    super(message);
    this.name = "HttpResponseError";
    this.status = status;
  }
}

export function readFailure(error: unknown): "denied" | "missing" | "unavailable" {
  if (error instanceof HttpResponseError) {
    if (error.status === 401 || error.status === 403) return "denied";
    if (error.status === 404 || error.status === 410) return "missing";
  }
  return "unavailable";
}

function apiMessage(value: unknown): string {
  if (typeof value === "string") return value.trim();
  if (!value || typeof value !== "object") return "";
  if (Array.isArray(value)) {
    // FastAPI includes the submitted input alongside each validation error.
    // Show only its field and message.
    return value.flatMap(issue => {
      if (!issue || typeof issue.msg !== "string") return [];
      const field = Array.isArray(issue.loc) ? issue.loc.filter((part: unknown) => part !== "body").join(".") : "";
      return [field ? `${field}: ${issue.msg}` : issue.msg];
    }).join("\n");
  }
  if ("message" in value && typeof value.message === "string") return value.message.trim();
  return "";
}

export async function readResponseError(response: Response, quota?: (payload: unknown) => string | null): Promise<string> {
  const zh = isChinese();
  if (response.status === 403 && response.headers.get("X-Venus-Error") === "workspace-origin") {
    return submissionHint("origin");
  }
  const fallback = zh ? `请求失败（HTTP ${response.status}）。` : `Request failed (HTTP ${response.status}).`;
  const text = await response.text().catch(() => "");
  if (!text.trim() || response.headers.get("Content-Type")?.includes("text/html") || /^\s*</.test(text)) return fallback;
  let data;
  try {
    data = JSON.parse(text);
  } catch {
    return response.headers.get("Content-Type")?.includes("json") ? fallback : text.trim();
  }
  if (response.status === 429 && data?.detail?.code === "AGENT_MODEL_RATE_LIMIT") return submissionHint("provider");
  return quota?.(data) || apiMessage(data?.detail) || apiMessage(data?.error) || apiMessage(data) || fallback;
}
