import { HttpResponseError, readResponseError } from "./responseError";
import type { SessionMeta } from "./chatSessions";
import { shareRead, invalidateRead } from "./readRequests";
import { validateUploads } from "./uploadLimits";
import { quotaHeaders, quotaError, fetchQuota } from "./onlineQuota";
export type AgentExecutionSelection = { harness: string; model_id: string };
export type AgentExecutionOptions = {
  default: AgentExecutionSelection;
  shared_default_model: string;
  combinations: Array<{ harness: string; model_id: string; ready: boolean; reasons: string[]; retry_after?: number }>;
  models: Array<{ id: string; label: string; provider: string; model: string; ready: boolean; free?: boolean }>;
  harnesses: Array<{ id: string; label: string; ready: boolean; reason?: string; model_catalog: string }>;
};

export async function getAgentExecutionOptions(signal?: AbortSignal): Promise<AgentExecutionOptions> {
  const controller = new AbortController();
  const cancel = () => controller.abort(signal?.reason);
  if (signal?.aborted) cancel();
  else signal?.addEventListener("abort", cancel, { once: true });
  const timeout = setTimeout(() => controller.abort(new DOMException("Model options timed out", "TimeoutError")), 15_000);
  try {
    const response = await fetch(`${API_ROOT}/api/chat/agent-execution-options`, { signal: controller.signal, cache: "no-store" });
    if (!response.ok) throw new Error(`Execution options: HTTP ${response.status}`);
    const data = await response.json();
    const record = (value: unknown): value is Record<string, unknown> => value !== null && typeof value === "object" && !Array.isArray(value);
    const strings = (value: unknown) => Array.isArray(value) && value.every(item => typeof item === "string");
    if (!record(data) || !record(data.default)
      || typeof data.default.harness !== "string" || typeof data.default.model_id !== "string"
      || typeof data.shared_default_model !== "string"
      || !Array.isArray(data.harnesses) || !data.harnesses.every(item => record(item)
        && typeof item.id === "string" && typeof item.label === "string" && typeof item.ready === "boolean")
      || !Array.isArray(data.models) || !data.models.every(item => record(item)
        && [item.id, item.label, item.provider, item.model].every(value => typeof value === "string") && typeof item.ready === "boolean")
      || !Array.isArray(data.combinations) || !data.combinations.every(item => record(item)
        && typeof item.harness === "string" && typeof item.model_id === "string" && typeof item.ready === "boolean" && strings(item.reasons)
        && (item.retry_after === undefined || (typeof item.retry_after === "number" && Number.isInteger(item.retry_after)
          && item.retry_after >= 1 && item.retry_after <= 3600)))) {
      throw new Error("Invalid model options response");
    }
    return data as AgentExecutionOptions;
  } finally {
    clearTimeout(timeout);
    signal?.removeEventListener("abort", cancel);
  }
}

export type ChatHistoryItem = {
  role: string;
  content: string;
  role_id?: string;
  /** Marker for ephemeral placeholder messages (thinking / summarizing / writing-*).
   * Set by backend graph nodes so the frontend can detect a placeholder without
   * matching localized substrings. */
  phase?: string;
  /** kimi-code engine writes message kind. "thinking" → collapsible reasoning
   * block rendered above the answer; "status" → foldable research noise;
   * "text" (or undefined) → regular message. */
  kind?: "text" | "thinking" | "status" | "checkpoint" | "compaction" | "model_result";
  /** Host-produced prediction files and scope, separate from model-authored text. */
  model_result?: {
    receipt_id: string;
    scope_markdown: string;
    files: Partial<Record<"report" | "csv" | "json", string>>;
    file_error?: boolean;
  };
  /** Optional kimi turn id; used to group thinking + text from the same turn. */
  turn_id?: string;
};

/** Prepared input estimate from the last Agent request, after any compaction. */
export type AgentContextInfo = {
  estimated_tokens?: number;
  budget?: number;
  compacted?: boolean;
  previous_estimated_tokens?: number;
  retained_turns?: number;
  summarized_turns?: number;
};

export type KimiContextInfo = {
  context_tokens?: number;
  max_context_tokens?: number;
  context_usage?: number;
  model?: string;
  permission?: string;
  plan_mode?: boolean;
  status?: string;
};

export type ClarificationQuestion = {
  question: string;
  options: string[];
  allow_multiple: boolean;
  header?: string;
  allow_other?: boolean;
  other_label?: string;
};

export type KimiPendingQuestion = {
  question_id: string;
  question_count: number;
};

export type KimiPendingApproval = {
  approval_id: string;
  tool_name: string;
  option_labels: string[];
  approval_prompt?: string;
  plan_markdown?: string;
};

export type ClarificationAnswer = {
  question_index: number;
  selected_options: number[];
  custom_text: string;
};

export type PlanStep = {
  step: number;
  task_description: string;
  tool_name: string;
  tool_input: Record<string, unknown>;
};

export type SecurityEvent = {
  ts: string;
  tool: string;
  action: string;
  reason: string;
  input_preview: string;
};

export type ChatSnapshot = {
  pending_interaction?: import("./interactions").UserInteraction | null;
  active_run?: { id: string; kind: string; status: string } | null;
  event_cursor?: string;
  execution?: (AgentExecutionSelection & { provider: string; model: string; profile_sha256: string }) | null;
  agent_last_outcome?: string;
  agent_failure_code?: string;
  agent_context?: AgentContextInfo | null;
  session_id: string;
  model_name: string;
  created_at: string;
  history: ChatHistoryItem[];
  conversation_log: Array<Record<string, unknown>>;
  tool_executions: Array<Record<string, unknown>>;
  status: string;
  clarification_questions: ClarificationQuestion[];
  plan: PlanStep[];
  waiting_for: string;
  security_events?: SecurityEvent[];
  /** Product chat mode when backend persists it: science_agent | science_expert. */
  chat_mode?: string;
  /** Backend engine for the session/turn: kimi-code | graph. */
  engine?: string;
  /** Science Agent AskUserQuestion gate (redacted). */
  kimi_pending_question?: KimiPendingQuestion | null;
  /** Science Agent Approve/Reject gate (redacted). */
  kimi_pending_approval?: KimiPendingApproval | null;
  approval_prompt?: string;
  plan_markdown?: string;
  /** Explicit opt-in: pause after each research sub-report. */
  review_sub_reports?: boolean;
  /** SC paper-level manuscript (default on; kept for API compat). */
  full_manuscript?: boolean;
  /** Science Agent context window usage from kimi status. */
  kimi_context?: KimiContextInfo | null;
  /** Science Agent Plan mode (Kimi /plan). */
  kimi_plan_mode?: boolean;
};

/** Stream body fields for POST .../messages/stream (extra keys ignored by older backends). */
export type ChatStreamBody = {
  execution?: AgentExecutionSelection;
  text: string;
  model?: string;
  custom_model_config?: {
    model_name: string;
    api_key: string;
    base_url: string;
  };
  custom_model_id?: string;
  attachment_paths?: string[];
  lang?: string;
  /** Product mode: science_agent | science_expert */
  chat_mode?: string;
  /** Engine override / hint: kimi-code | graph */
  engine?: string;
};

export type ChatQuota = {
  mode: string;
  enforced: boolean;
  limit: number | null;
  used: number;
  remaining: number | null;
};

export type InsightsMeta = {
  generated_at: string;
  time_range: { from: string; to: string };
  filters_applied: Record<string, string | null>;
};

export type InsightsOverview = InsightsMeta & {
  data: {
    total_calls: number;
    successful_calls: number;
    failed_calls: number;
    success_rate: number;
    active_owners: number;
    unique_ips: number;
    input_tokens: number;
    output_tokens: number;
    total_tokens: number;
    estimated_cost_usd: number;
  };
};

export type InsightsToolCalls = InsightsMeta & {
  data: {
    group_by: string;
    rows: Array<{
      bucket: string;
      tool_name?: string;
      calls: number;
      successful_calls: number;
      failed_calls: number;
      avg_latency_ms: number;
      total_tokens: number;
    }>;
  };
};

export type InsightsIpDistribution = InsightsMeta & {
  data: {
    level: string;
    rows: Array<{
      country_code: string;
      region: string;
      pv: number;
      uv: number;
    }>;
  };
};

export type InsightsTokenUsage = InsightsMeta & {
  data: {
    group_by: string;
    rows: Array<{
      bucket: string;
      model: string;
      tool_name: string;
      input_tokens: number;
      output_tokens: number;
      total_tokens: number;
      estimated_cost_usd: number;
    }>;
  };
};

export type InsightsMap = InsightsMeta & {
  data: {
    rows: Array<{
      country_code: string;
      pv: number;
      uv: number;
      intensity: number;
    }>;
  };
};

const API_ROOT = "";
const CHAT_SESSION_TOKEN_MAP_KEY = "vf2_chat_session_token_map";

type ChatSessionTokenEntry = {
  token: string;
  expires_at: string;
};

type ChatSessionTokenMap = Record<string, ChatSessionTokenEntry>;

function loadTokenMap(): ChatSessionTokenMap {
  try {
    let raw = localStorage.getItem(CHAT_SESSION_TOKEN_MAP_KEY);
    if (!raw) {
      raw = sessionStorage.getItem(CHAT_SESSION_TOKEN_MAP_KEY);
      if (raw) {
        localStorage.setItem(CHAT_SESSION_TOKEN_MAP_KEY, raw);
        sessionStorage.removeItem(CHAT_SESSION_TOKEN_MAP_KEY);
      }
    }
    if (!raw) return {};
    const parsed = JSON.parse(raw) as ChatSessionTokenMap;
    return parsed && typeof parsed === "object" ? parsed : {};
  } catch {
    return {};
  }
}

function saveTokenMap(map: ChatSessionTokenMap) {
  try { localStorage.setItem(CHAT_SESSION_TOKEN_MAP_KEY, JSON.stringify(map)); }
  catch { try { sessionStorage.setItem(CHAT_SESSION_TOKEN_MAP_KEY, JSON.stringify(map)); } catch { /* Visitor cookie permits server recovery. */ } }
}

function persistSessionToken(sessionId: string, token: string, expiresAt: string) {
  if (!sessionId || !token) return;
  const map = loadTokenMap();
  map[sessionId] = { token, expires_at: expiresAt };
  saveTokenMap(map);
}

function readSessionToken(sessionId: string): string {
  const map = loadTokenMap();
  const entry = map[sessionId];
  if (!entry?.token) return "";
  if (entry.expires_at) {
    const ts = Date.parse(entry.expires_at);
    if (!Number.isNaN(ts) && Date.now() >= ts) {
      delete map[sessionId];
      saveTokenMap(map);
      return "";
    }
  }
  return entry.token;
}

export function getChatSessionAuthHeaders(sessionId: string): Record<string, string> {
  const token = readSessionToken(sessionId);
  return { ...quotaHeaders(), ...(token ? { "x-session-access-token": token } : {}) };
}

function sessionListReadKey() {
  return "sessions:" + JSON.stringify(quotaHeaders());
}

export async function createChatSession(chatMode: "science_agent" | "science_expert" = "science_agent") {
  const historyKey = sessionListReadKey();
  const res = await fetch(`${API_ROOT}/api/chat/sessions`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...quotaHeaders() },
    body: JSON.stringify({ chat_mode: chatMode }),
  });
  if (!res.ok) {
    throw new Error(await readResponseError(res, quotaError));
  }
  const data = (await res.json()) as {
    session_id: string;
    model_name: string;
    created_at: string;
    session_access_token?: string;
    token_expires_at?: string;
  };
  invalidateRead(historyKey);
  if (data.session_access_token) {
    persistSessionToken(data.session_id, data.session_access_token, data.token_expires_at || "");
  }
  return data;
}

export async function listChatSessions() {
  return shareRead(sessionListReadKey(), async () => {
  const res = await fetch(`${API_ROOT}/api/chat/sessions`, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(await readResponseError(res, quotaError));
  }
  return res.json() as Promise<{ sessions: SessionMeta[] }>;
  });
}

function sessionReadKey(sessionId: string) {
  return "session:" + sessionId + JSON.stringify(getChatSessionAuthHeaders(sessionId));
}

export function invalidateChatSessionRead(sessionId: string) {
  invalidateRead(sessionReadKey(sessionId));
}

// Never interpret a corrupt or unrelated response as an empty, unlocked chat.
export function checkedSession(snapshot: ChatSnapshot, sessionId: string): ChatSnapshot {
  const selection = snapshot?.execution;
  const structuredRows = [snapshot?.tool_executions, snapshot?.security_events, snapshot?.clarification_questions, snapshot?.plan];
  if (snapshot?.session_id !== sessionId || !Array.isArray(snapshot.history)
    || !snapshot.history.every(row => typeof row?.role === "string" && row.role.trim() && typeof row.content === "string")
    || structuredRows.some(rows => rows !== undefined && (!Array.isArray(rows)
      || !rows.every(row => row !== null && typeof row === "object" && !Array.isArray(row))))
    || (snapshot.conversation_log !== undefined && !Array.isArray(snapshot.conversation_log))
    || (snapshot.status !== undefined && typeof snapshot.status !== "string")
    || (snapshot.active_run != null && (typeof snapshot.active_run.id !== "string"
      || typeof snapshot.active_run.status !== "string" || typeof snapshot.active_run.kind !== "string"))
    || (selection != null && (typeof selection.harness !== "string" || !selection.harness.trim()
      || typeof selection.model_id !== "string" || !selection.model_id.trim()))) {
    throw new Error("Unexpected conversation response");
  }
  return snapshot;
}

export async function getChatSession(sessionId: string) {
  return shareRead(sessionReadKey(sessionId), async () => {
  const res = await fetch(`${API_ROOT}/api/chat/sessions/${encodeURIComponent(sessionId)}`, {
    // Session state changes while the user is on other pages; never reuse a
    // cached GET or soft-return keeps showing a stale Thinking bubble.
    cache: "no-store",
    signal: AbortSignal.timeout(15_000),
    headers: getChatSessionAuthHeaders(sessionId)
  });
  if (!res.ok) {
    throw new HttpResponseError(res.status, await readResponseError(res, quotaError));
  }
  const snapshot = await res.json() as ChatSnapshot;
  return checkedSession(snapshot, sessionId);
  });
}

export async function deleteChatSession(sessionId: string) {
  const historyKey = sessionListReadKey();
  const res = await fetch(`${API_ROOT}/api/chat/sessions/${encodeURIComponent(sessionId)}`, {
    method: "DELETE",
    headers: getChatSessionAuthHeaders(sessionId)
  });
  if (!res.ok) {
    throw new Error(await readResponseError(res, quotaError));
  }
  const result = await res.json() as { success: boolean; session_id: string };
  invalidateRead(historyKey);
  const tokens = loadTokenMap(); delete tokens[sessionId]; saveTokenMap(tokens);
  localStorage.setItem('vf_library_revision', String(Date.now()));
  window.dispatchEvent(new Event('vf:library-changed'));
  return result;
}

export async function uploadFiles(sessionId: string, files: File[]) {
  await validateUploads(files);
  const form = new FormData();
  files.forEach((file) => form.append("files", file));
  const res = await fetch(
    `${API_ROOT}/api/chat/sessions/${encodeURIComponent(sessionId)}/attachments`,
    {
      method: "POST",
      headers: getChatSessionAuthHeaders(sessionId),
      body: form
    }
  );
  if (!res.ok) {
    throw new Error(await readResponseError(res, quotaError));
  }
  return res.json() as Promise<{ files: Array<{ name: string; path: string; size: number }> }>;
}

export async function cancelChatSession(sessionId: string) {
  const res = await fetch(`${API_ROOT}/api/chat/sessions/${encodeURIComponent(sessionId)}/cancel`, {
    method: "POST",
    headers: getChatSessionAuthHeaders(sessionId)
  });
  if (!res.ok) {
    throw new Error(await readResponseError(res, quotaError));
  }
  return res.json() as Promise<{ success: boolean; status: string }>;
}

export async function deleteCustomModelCache(customModelId: string) {
  const res = await fetch(`${API_ROOT}/api/chat/models/custom/${encodeURIComponent(customModelId)}`, {
    method: "DELETE",
  });
  if (!res.ok) {
    throw new Error(await readResponseError(res, quotaError));
  }
  return res.json() as Promise<{ success: boolean; custom_model_id: string; cleared_sessions: string[] }>;
}

export async function getChatQuota() { return fetchQuota() as Promise<ChatQuota>; }

export function getClarificationRespondUrl(sessionId: string): string {
  return `${API_ROOT}/api/chat/sessions/${encodeURIComponent(sessionId)}/clarification/respond/stream`;
}

export function getAskUserRespondUrl(sessionId: string): string {
  return `${API_ROOT}/api/chat/sessions/${encodeURIComponent(sessionId)}/ask-user/respond/stream`;
}

export function getApprovalDecideUrl(sessionId: string): string {
  return `${API_ROOT}/api/chat/sessions/${encodeURIComponent(sessionId)}/approval/decide/stream`;
}

export async function agentCompact(sessionId: string, instruction = "") {
  const res = await fetch(
    `${API_ROOT}/api/chat/sessions/${encodeURIComponent(sessionId)}/agent/compact`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...getChatSessionAuthHeaders(sessionId),
      },
      body: JSON.stringify({ instruction }),
    }
  );
  if (!res.ok) {
    throw new Error(await readResponseError(res, quotaError));
  }
  return res.json() as Promise<{ success: boolean; snapshot: ChatSnapshot }>;
}

export async function agentSetPlanMode(sessionId: string, planMode: boolean) {
  const res = await fetch(
    `${API_ROOT}/api/chat/sessions/${encodeURIComponent(sessionId)}/agent/profile`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...getChatSessionAuthHeaders(sessionId),
      },
      body: JSON.stringify({ plan_mode: planMode }),
    }
  );
  if (!res.ok) {
    throw new Error(await readResponseError(res, quotaError));
  }
  return res.json() as Promise<{ success: boolean; kimi_plan_mode: boolean; snapshot: ChatSnapshot }>;
}

export async function agentResetContext(sessionId: string) {
  const res = await fetch(
    `${API_ROOT}/api/chat/sessions/${encodeURIComponent(sessionId)}/agent/reset-context`,
    {
      method: "POST",
      headers: getChatSessionAuthHeaders(sessionId),
    }
  );
  if (!res.ok) {
    throw new Error(await readResponseError(res, quotaError));
  }
  return res.json() as Promise<{ success: boolean; snapshot: ChatSnapshot }>;
}

export async function agentForkSession(sessionId: string, title = "") {
  const res = await fetch(
    `${API_ROOT}/api/chat/sessions/${encodeURIComponent(sessionId)}/agent/fork`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...getChatSessionAuthHeaders(sessionId),
      },
      body: JSON.stringify({ title }),
    }
  );
  if (!res.ok) {
    throw new Error(await readResponseError(res, quotaError));
  }
  return res.json() as Promise<{ success: boolean; kimi_session_id: string; snapshot: ChatSnapshot }>;
}

export async function agentStatus(sessionId: string) {
  const res = await fetch(
    `${API_ROOT}/api/chat/sessions/${encodeURIComponent(sessionId)}/agent/status`,
    { headers: getChatSessionAuthHeaders(sessionId) }
  );
  if (!res.ok) {
    throw new Error(await readResponseError(res, quotaError));
  }
  return res.json() as Promise<{
    success: boolean;
    kimi_session_id: string;
    kimi_context: KimiContextInfo;
    kimi_plan_mode: boolean;
  }>;
}

export function getPlanConfirmUrl(sessionId: string): string {
  return `${API_ROOT}/api/chat/sessions/${encodeURIComponent(sessionId)}/plan/confirm/stream`;
}

export function getSubReportDecideUrl(sessionId: string): string {
  return `${API_ROOT}/api/chat/sessions/${encodeURIComponent(sessionId)}/sub-report/decide/stream`;
}

export function getExperimentReportUrl(sessionId: string): string {
  return `${API_ROOT}/api/chat/sessions/${encodeURIComponent(sessionId)}/report`;
}

export async function downloadExperimentReport(sessionId: string) {
  const res = await fetch(getExperimentReportUrl(sessionId), {
    headers: getChatSessionAuthHeaders(sessionId),
  });
  if (!res.ok) {
    throw new Error(await readResponseError(res, quotaError));
  }
  const disposition = res.headers.get("Content-Disposition") || "";
  const filenameMatch = disposition.match(/filename="?([^"]+)"?/);
  const filename = filenameMatch?.[1] || `experiment_report_${sessionId.slice(0, 8)}.md`;
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

export async function exportChatSessionBundle(sessionId: string) {
  const res = await fetch(`${API_ROOT}/api/chat/sessions/${encodeURIComponent(sessionId)}/export`, {
    method: "POST",
    headers: getChatSessionAuthHeaders(sessionId),
  });
  if (!res.ok) {
    throw new Error(await readResponseError(res, quotaError));
  }
  const disposition = res.headers.get("Content-Disposition") || "";
  const filenameMatch = disposition.match(/filename="?([^"]+)"?/);
  const filename = filenameMatch?.[1] || `chat_export_${sessionId.slice(0, 8)}.zip`;
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

export function getStepDecideUrl(sessionId: string): string {
  return `${API_ROOT}/api/chat/sessions/${encodeURIComponent(sessionId)}/step/decide/stream`;
}

export async function iterationDecide(
  sessionId: string,
  action: "satisfied" | "modify_plan" | "continue"
) {
  const res = await fetch(
    `${API_ROOT}/api/chat/sessions/${encodeURIComponent(sessionId)}/iteration/decide`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...getChatSessionAuthHeaders(sessionId),
      },
      body: JSON.stringify({ action }),
    }
  );
  if (!res.ok) {
    throw new Error(await readResponseError(res, quotaError));
  }
  return res.json() as Promise<{ success: boolean; status: string; plan?: PlanStep[] }>;
}

export async function submitFeedback(
  sessionId: string,
  messageIndex: number,
  rating: "like" | "dislike",
  comment: string = ""
) {
  const res = await fetch(
    `${API_ROOT}/api/chat/sessions/${encodeURIComponent(sessionId)}/feedback`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...getChatSessionAuthHeaders(sessionId),
      },
      body: JSON.stringify({ message_index: messageIndex, rating, comment }),
    }
  );
  if (!res.ok) {
    throw new Error(await readResponseError(res, quotaError));
  }
  return res.json() as Promise<{ success: boolean; session_id: string; message_index: number }>;
}

function withTimeRange(fromIso: string, toIso: string) {
  const params = new URLSearchParams();
  params.set("from", fromIso);
  params.set("to", toIso);
  return params;
}

type InsightsEndpoints = {
  overview: InsightsOverview;
  "tool-calls": InsightsToolCalls;
  "ip-distribution": InsightsIpDistribution;
  "token-usage": InsightsTokenUsage;
  map: InsightsMap;
};

async function getInsights<K extends keyof InsightsEndpoints>(path: K, params: URLSearchParams): Promise<InsightsEndpoints[K]> {
  const res = await fetch(`${API_ROOT}/api/settings/insights/${path}?${params.toString()}`);
  if (!res.ok) throw new HttpResponseError(res.status, "Insights unavailable");
  const body = await res.json();
  const data = body?.data;
  const valid = path === "overview"
    ? ["total_calls", "active_owners", "unique_ips", "total_tokens", "input_tokens", "output_tokens",
       "estimated_cost_usd", "success_rate"].every(key => Number.isFinite(data?.[key]))
    : Array.isArray(data?.rows) && data.rows.every((row: unknown) => row != null && typeof row === "object");
  if (!valid) throw new Error("Invalid insights response");
  return body;
}

export async function getInsightsOverview(fromIso: string, toIso: string) {
  const params = withTimeRange(fromIso, toIso);
  return getInsights("overview", params);
}

export async function getInsightsToolCalls(fromIso: string, toIso: string, groupBy: "tool" | "day" | "hour") {
  const params = withTimeRange(fromIso, toIso);
  params.set("group_by", groupBy);
  return getInsights("tool-calls", params);
}

export async function getInsightsIpDistribution(fromIso: string, toIso: string, level: "country" | "region") {
  const params = withTimeRange(fromIso, toIso);
  params.set("level", level);
  return getInsights("ip-distribution", params);
}

export async function getInsightsTokenUsage(fromIso: string, toIso: string, groupBy: "model" | "tool" | "day") {
  const params = withTimeRange(fromIso, toIso);
  params.set("group_by", groupBy);
  return getInsights("token-usage", params);
}

export async function getInsightsMap(fromIso: string, toIso: string) {
  const params = withTimeRange(fromIso, toIso);
  return getInsights("map", params);
}
