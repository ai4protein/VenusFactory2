import { getChatSessionAuthHeaders } from "./api";
import { QUOTA_CHANGED, quotaError } from "./onlineQuota";
import { readResponseError } from "./responseError";

export const topics = ["review_indexing", "open_access"] as const;
export const steps = ["agent", "scientist", "researcher"] as const;
// One proposed update per paired gate/audit period in the current snapshot.
export const maxGeneration = 3;
const runIdPattern = /^[0-9a-f]{32}$/;
export type Topic = typeof topics[number];
export type Step = typeof steps[number];
export type EvidenceRun = {
  id: string; topic: Topic; step: Step; status: "complete" | "failed" | "running";
  route: string; model: string; summary: string; total_tokens: number | null;
  created_at: string; parent_id?: string | null; decision?: string | null; error?: string | null;
  generation?: number; governor?: string; decision_reason?: keyof typeof decisionActions;
  feedback_year?: number; feedback_label?: typeof feedbackLabels[number];
};
export type Notebook = {
  route: "desktop" | "free"; model: string; steps: Step[]; runs: EvidenceRun[];
  diagnostics?: boolean; new_governor?: "learning-v1";
};

const reviewActions = {
  gate_no_gain: "reject", gate_uncertain: "reject", audit_no_gain: "rollback",
  journal_sensitive: "rollback", audit_uncertain: "rollback", replicated: "accept",
} as const;
const decisionActions = {
  ...reviewActions, credit_gate: "reject", credit_audit: "rollback",
  credit_gain: "rollback", credit_passed: "accept",
} as const;
const feedbackLabels = ["false_reject", "false_accept", "false_rollback", "tie", "correct"] as const;
export type DecisionReview = {
  run_id: string; recorded: string; reason: keyof typeof reviewActions;
  action: "reject" | "rollback" | "accept"; gate_year: number; audit_year: number;
  gate_z: number; audit_z: number; positive_gates: number; misses: number;
};

function isRun(value: unknown): value is EvidenceRun {
  if (!value || typeof value !== "object") return false;
  const r = value as EvidenceRun;
  return typeof r.id === "string" && runIdPattern.test(r.id)
    && (r.parent_id == null || (typeof r.parent_id === "string" && runIdPattern.test(r.parent_id)))
    && (r.generation === undefined || (Number.isSafeInteger(r.generation) && r.generation >= 0))
    && (r.governor === undefined || typeof r.governor === "string")
    && (r.governor !== "learning-v1" || r.route === "desktop")
    && (r.decision_reason === undefined || (typeof r.decision_reason === "string"
      && Object.prototype.hasOwnProperty.call(decisionActions, r.decision_reason)
      && r.decision_reason.startsWith("credit_") === (r.governor === "learning-v1")
      && decisionActions[r.decision_reason] === r.decision))
    && ((r.feedback_year === undefined && r.feedback_label === undefined)
      || (r.governor === "learning-v1" && r.step === "scientist" && r.generation === 3
        && r.feedback_year === 2021 && r.feedback_label !== undefined && feedbackLabels.includes(r.feedback_label)))
    && topics.includes(r.topic) && steps.includes(r.step)
    && ["complete", "failed", "running"].includes(r.status)
    && [r.summary, r.route, r.model, r.created_at].every(v => typeof v === "string")
    && Number.isFinite(Date.parse(r.created_at))
    && [r.error, r.decision].every(v => v == null || typeof v === "string")
    && (r.total_tokens === null || (Number.isSafeInteger(r.total_tokens) && r.total_tokens >= 0));
}

export function notebookOptions(value: unknown, local: boolean): Notebook | null {
  if (!value || typeof value !== "object") return null;
  const data = value as Notebook & { enabled: boolean };
  if (data.enabled !== true || (data.route !== "free" && !(local && data.route === "desktop"))
    || typeof data.model !== "string" || !Array.isArray(data.steps)
    || !Array.isArray(data.runs) || !data.runs.every(r => isRun(r) && r.route === data.route
      && !(r.route === "free" && r.step === "scientist"))) return null;
  const allowed = steps.filter(step => data.steps.includes(step) && (step !== "scientist" || data.route === "desktop"));
  const diagnostics = data.diagnostics === true && data.route === "desktop" && allowed.includes("scientist");
  const learning = data.new_governor === "learning-v1" && data.route === "desktop" && allowed.includes("scientist");
  return allowed.length ? { route: data.route, model: data.model, steps: allowed, runs: data.runs, diagnostics,
    new_governor: learning ? "learning-v1" : undefined } : null;
}

export function parentRuns(runs: EvidenceRun[], topic: Topic) {
  return runs.filter(r => r.topic === topic && r.status === "complete" && r.step !== "researcher")
    .sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at));
}

export function stepRequest(book: Notebook, topic: Topic, step: Step, parentId: string) {
  if (!book.steps.includes(step) || !topics.includes(topic) || book.runs.some(r => r.status === "running")) return null;
  if (step === "agent") return { step, topic };
  if (!parentId) return step === "scientist" ? { step, topic } : null;
  const parent = parentRuns(book.runs, topic).find(r => r.id === parentId);
  if (!parent || parent.route !== book.route) return null;
  if (step === "scientist" && (parent.generation ?? 0) >= maxGeneration) return null;
  return { step, topic, parent_id: parentId };
}

function endpoint(sessionId: string) {
  if (!sessionId || /^\.{1,2}$/.test(sessionId)) throw new Error("Invalid session.");
  return `/api/chat/sessions/${encodeURIComponent(sessionId)}/evidence`;
}

function options(sessionId: string, signal: AbortSignal): RequestInit {
  return { signal, headers: getChatSessionAuthHeaders(sessionId), cache: "no-store", mode: "same-origin", redirect: "error" };
}

export async function loadNotebook(sessionId: string, local: boolean, signal: AbortSignal) {
  const response = await fetch(endpoint(sessionId), options(sessionId, signal));
  return response.ok ? notebookOptions(await response.json(), local) : null;
}

export async function submitStep(sessionId: string, body: NonNullable<ReturnType<typeof stepRequest>>, signal: AbortSignal) {
  const request = options(sessionId, signal);
  const response = await fetch(endpoint(sessionId), {
    ...request, method: "POST", headers: { ...request.headers, "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) throw new Error(await readResponseError(response, quotaError));
  window.dispatchEvent(new Event(QUOTA_CHANGED));
  const run: unknown = await response.json();
  if (!isRun(run) || run.topic !== body.topic || run.step !== body.step
    || (run.parent_id ?? undefined) !== body.parent_id) return null;
  return run;
}

export async function fetchBundle(sessionId: string, runId: string, signal: AbortSignal) {
  if (!runIdPattern.test(runId)) throw new Error("Invalid record.");
  const response = await fetch(`${endpoint(sessionId)}/${runId}/bundle`, options(sessionId, signal));
  if (!response.ok) throw new Error(await readResponseError(response, quotaError));
  if (!/^application\/(?:zip|octet-stream)\b/i.test(response.headers.get("Content-Type") || "")) return null;
  return response.blob();
}

export async function fetchDiagnostic(sessionId: string, run: EvidenceRun, signal: AbortSignal) {
  if (!runIdPattern.test(run.id) || run.route !== "desktop" || run.status !== "complete"
    || run.step !== "scientist" || (run.governor && run.governor !== "original") || !run.decision) return null;
  const response = await fetch(`${endpoint(sessionId)}/${run.id}/diagnostic`, options(sessionId, signal));
  if (!response.ok) return null;
  const d: DecisionReview = await response.json();
  if (!d || d.run_id !== run.id || d.recorded !== run.decision
    || !Object.prototype.hasOwnProperty.call(reviewActions, d.reason) || reviewActions[d.reason] !== d.action
    || ![d.gate_year, d.audit_year, d.positive_gates, d.misses].every(Number.isSafeInteger)
    || d.gate_year + 1 !== d.audit_year || d.misses < 0 || d.misses > d.positive_gates
    || ![d.gate_z, d.audit_z].every(z => Number.isFinite(z) && z >= 0)) return null;
  return d;
}
