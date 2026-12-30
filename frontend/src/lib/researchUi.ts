import type { ExecutionCatalog, ExecutionSelection, ScienceGoal } from "./scienceGoals";

export function modelStopText(reason: NonNullable<ScienceGoal["stop_reason"]>, lang: string) {
  const zh = lang === "zh";
  const labels: Record<string, [string, string]> = {
    rate_limit: ["Model provider rate limit", "模型服务限流"], quota: ["Model provider quota exhausted", "模型服务额度已用完"],
    access: ["Model provider denied access", "模型服务拒绝访问"], authentication: ["Model provider authentication failed", "模型服务认证失败"],
    configuration: ["Model route unavailable", "模型服务线路不可用"],
  };
  const limitLabels: Record<string, [string, string]> = {
    max_cycles: ["iterations", "轮数"], model_calls: ["model requests", "模型调用次数"],
    tool_calls: ["tool calls", "工具调用次数"], wall_seconds: ["elapsed time", "运行时间"],
  };
  const language = zh ? 1 : 0;
  const title = (labels[reason.code] ?? ["Model service unavailable", "模型服务不可用"])[language] + ` (HTTP ${reason.http_status})`;
  const details = [zh ? `第 ${reason.cycle} 轮。` : `Iteration ${reason.cycle}.`];
  if (reason.role) details.push(zh ? `${reason.role} 的请求受到限流。` : `The ${reason.role} request was rate-limited.`);
  if (reason.sc_review_recorded === false) details.push(zh ? "本轮 SC 评审未完成。" : "SC review was not completed for this iteration.");
  const limits = reason.limits_reached.map(key => limitLabels[key]?.[language] ?? key);
  if (limits.length) details.push(zh ? `已达上限：${limits.join("、")}。` : `Run limits reached: ${limits.join(", ")}.`);
  return { title, detail: details.join(zh ? "" : " ") };
}

export function projectFileListing(project: ScienceGoal["project"], visible: number) {
  if (!project) return { total: String(visible), partial: false };
  // Older summaries marked truncation only when the counting scan hit its cap.
  const exact = project.file_count_is_exact ?? !project.truncated;
  const count = Math.max(visible, project.file_count);
  const lowerBound = !exact || visible > project.file_count;
  return {
    total: `${count}${lowerBound ? "+" : ""}`,
    partial: Boolean(project.truncated) || lowerBound || visible < count,
  };
}

/** Display and admission helpers for this workspace's free-model policy. */
export function isFreeResearchModel(model: { free?: boolean; provider?: string; model?: string; id?: string }): boolean {
  return model.free === true;
}

export function reportResumeModels<T extends { id: string; free: boolean; ready: boolean }>(
  visible: T[], job?: { id: string; model_id?: string; reviewer_model_id?: string },
  selection?: { jobId: string; modelId: string },
) {
  const available = visible.filter(item => item.ready && item.free);
  const canReuse = Boolean(job && visible.some(item => item.ready && item.id === job.model_id) &&
    available.some(item => item.id === (job.reviewer_model_id || job.model_id)));
  const replacement = job && selection?.jobId === job.id && available.some(item => item.id === selection.modelId)
    ? selection.modelId : undefined;
  return { available, canReuse, replacement };
}

export function availabilityReason(reason: string | undefined, zh: boolean): string {
  const reasons: Record<string, [string, string]> = {
    web_interactions_pending: ["Not available in Web yet.", "暂未开放 Web 使用。"],
    adapter_pending: ["Not available in Web yet.", "暂未开放 Web 使用。"],
    model_protocol_incompatible: ["Choose a compatible model.", "请选择兼容模型。"],
    runtime_missing: ["Runtime unavailable.", "运行环境未配置。"],
    credential_unavailable: ["Add an API key.", "请配置 API Key。"],
    claude_controls_incompatible: ["Choose a compatible model.", "请选择兼容模型。"],
  };
  return reasons[reason || ""]?.[zh ? 1 : 0]
    || (zh ? "当前不可用。" : "Currently unavailable.");
}

export function sessionMatches(query: string, ...fields: Array<string | undefined>): boolean {
  const words = query.trim().toLocaleLowerCase().split(/\s+/).filter(Boolean);
  const text = fields.filter(Boolean).join(" ").toLocaleLowerCase();
  return words.every(word => text.includes(word));
}


export type ExecutionChoice = { harness: string; model_id: string; ready: boolean; reasons: string[]; retry_after?: number };

export function modelPause(choice?: ExecutionChoice): number {
  if (!choice || choice.ready || choice.reasons.length !== 1 || choice.reasons[0] !== "upstream_rate_limited") return 0;
  const seconds = choice.retry_after ?? 0;
  return Number.isInteger(seconds) && seconds > 0 && seconds <= 3600 ? seconds : 0;
}

export function modelAvailability(choices: ExecutionChoice[], harness: string, modelId: string, zh: boolean) {
  const choice = choices.find(c => c.harness === harness && c.model_id === modelId);
  if (choice?.ready) return { ready: true, label: "" };
  if (modelPause(choice)) return { ready: false, label: zh ? "模型服务限流" : "Rate limited" };
  const reasons = choice?.reasons || [];
  const label = reasons.includes("credential_unavailable") ? (zh ? "未配置 Key" : "No API key")
    : reasons.includes("free_model_required") ? (zh ? "付费模型" : "Paid model")
    : reasons.some(r => ["model_protocol_incompatible", "claude_controls_incompatible", "chat_controls_incompatible"].includes(r)) ? (zh ? "不兼容" : "Incompatible")
    : (zh ? "不可用" : "Unavailable");
  return { ready: false, label };
}

type Route = { id: string; free?: boolean };

/** Keep a selected route, but only use explicitly free routes as automatic replacements. */
export function preferredReadyModel(ready: Route[], current = "", fallback = "") {
  if (current && ready.some(m => m.id === current)) return current;
  const free = ready.filter(isFreeResearchModel);
  return free.find(m => m.id === fallback)?.id || free[0]?.id || "";
}

export function preferredModel(choices: ExecutionChoice[], models: Route[], harness: string, current = "", fallback = "") {
  const ready = new Set(choices.filter(c => c.harness === harness && c.ready).map(c => c.model_id));
  return preferredReadyModel(models.filter(m => ready.has(m.id)), current, fallback);
}

/** Repair a restored draft without silently switching a user's harness or opting into a paid route. */
export function restoreScientistExecution(saved: ExecutionSelection, catalog: ExecutionCatalog): ExecutionSelection {
  const { combinations } = catalog;
  if (combinations.some(c => c.ready && c.harness === saved.harness && c.model_id === saved.model_id)) return saved;

  const harness = catalog.harnesses.some(h => h.id === saved.harness) ? saved.harness : catalog.default.harness;
  const model_id = preferredModel(combinations, catalog.models, harness, "", catalog.default.model_id);
  return model_id ? { harness, model_id } : saved;
}

/** Labels never carry routing or pricing metadata; IDs still identify the route. */
export function modelName(model: { label?: string; model?: string; id?: string }): string {
  const label = (model.label || '').split(/\s+[·|]\s+/)[0].trim();
  const name = label || (model.model || model.id || '').split('/').pop() || '';
  return name.replace(/^[^:]+:\s+/, '').replace(/\s*\((?:free|免费)\)\s*$/i, '').replace(/:free$/i, '').trim();
}

export function visibleExecutionModels<T extends { id: string }>(models: T[], choices: ExecutionChoice[], harness: string, online: boolean): T[] {
  return models.filter(model => {
    const pair = choices.find(c => c.harness === harness && c.model_id === model.id);
    // Keep a temporary pause visible. Never expose an unconfigured online route.
    return Boolean(pair && (online ? pair.ready || modelPause(pair) > 0 : !pair.reasons.includes('credential_unavailable')));
  });
}

export function connectionNotice(message: string, zh: boolean): string {
  return /failed to fetch|fetch failed|network(?:error| request| error)?|connection (?:lost|closed|reset|interrupted)|econn(?:reset|refused)|load failed/i.test(message)
    ? (zh ? '连接已中断，请重试。' : 'Connection lost. Please try again.') : message;
}
