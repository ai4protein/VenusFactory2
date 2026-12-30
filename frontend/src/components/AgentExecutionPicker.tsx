import { useEffect, useState } from "react";
import { getAgentExecutionOptions, type AgentExecutionOptions, type AgentExecutionSelection } from "../lib/api";
import { preferredModel, modelAvailability, modelPause } from "../lib/researchUi";
import { executionModelItems } from "./ExecutionModelOptions";
import { ComposerSelect } from "./ComposerSelect";

export type AgentPickerStatus = "loading" | "ready" | "unavailable" | "unbound" | "retired" | "paused" | "error";

type Props = {
  value: AgentExecutionSelection | null;
  onChange: (value: AgentExecutionSelection | null, userInitiated?: boolean) => void;
  onStatusChange: (status: AgentPickerStatus) => void;
  onNewChat: () => void;
  locked: boolean; busy: boolean; lang: string; online: boolean; rateLimited?: boolean;
};

export function AgentExecutionPicker({ value, onChange, onStatusChange, onNewChat, locked, busy, lang, online, rateLimited = false }: Props) {
  const [options, setOptions] = useState<AgentExecutionOptions | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const zh = lang === "zh";
  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    setFailed(false);
    getAgentExecutionOptions(controller.signal).then(data => { if (active) setOptions(data); })
      .catch(() => { if (active) setFailed(true); });
    return () => { active = false; controller.abort(); };
  }, [attempt, rateLimited]);
  const pauses = options?.combinations.map(modelPause).filter(seconds => seconds > 0) ?? [];
  const recheck = pauses.length ? Math.min(...pauses) : 0;
  useEffect(() => {
    if (!recheck || failed) return;
    // Refresh the catalog once when a pause expires. Never resubmit a turn.
    const timer = window.setTimeout(() => setAttempt(v => v + 1), recheck * 1000 + 250);
    return () => window.clearTimeout(timer);
  }, [options, recheck, failed]);
  const paused = modelPause(options?.combinations.find(c => c.harness === value?.harness && c.model_id === value?.model_id)) > 0;
  useEffect(() => {
    if (!locked && !busy && options && !paused) {
      // A previous conversation can reference a harness no longer installed.
      // Never change a locked conversation or infer consent for a paid route.
      const retained = value && options.harnesses.some(item => item.id === value.harness && item.ready);
      const harness = retained ? value.harness : options.default.harness;
      const model_id = preferredModel(options.combinations, options.models, harness,
        retained ? value.model_id : "", options.shared_default_model);
      if (!value || value.harness !== harness || value.model_id !== model_id) onChange({ harness, model_id }, false);
    }
  }, [options, value, locked, busy, paused, onChange]);
  const harness = value?.harness || options?.default.harness || "";
  const modelItems = executionModelItems(options?.models || [], options?.combinations || [], harness, zh, online);
  const current = options?.harnesses.find(h => h.id === harness);
  const ready = current?.ready && value && modelAvailability(options?.combinations || [], harness, value.model_id, zh).ready;
  const status: AgentPickerStatus = locked && value?.harness === "langgraph" ? "ready"
    : failed ? "error" : !options ? "loading"
    : locked && !value ? "unbound" : ready ? "ready"
    : paused || (!locked && recheck > 0 && !modelItems.some(m => !m.disabled)) ? "paused"
    : locked ? "retired" : "unavailable";
  useEffect(() => { onStatusChange(status); }, [status, onStatusChange]);
  function reload() {
    setOptions(null);
    setFailed(false);
    setAttempt(count => count + 1);
  }
  if (status === "unbound" || status === "retired" || (locked && status === "paused")) {
    return <>
      {(status === "retired" || status === "paused") && <button type="button" className="composer-picker" disabled={busy} onClick={reload}>
        {zh ? "重新检查" : "Check again"}
      </button>}
      <button type="button" className="composer-picker" disabled={busy} onClick={onNewChat}>
        {zh ? "新建对话" : "New chat"}
      </button>
    </>;
  }
  return <>
    {failed ? <span className="composer-picker-wrap">
      <button type="button" className="composer-picker" onClick={reload}
        aria-label={zh ? "重新加载模型和 Harness" : "Retry loading models and harnesses"}>
        <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M13 6a5 5 0 1 0 0 4M13 2v4H9"/></svg>
        <span>{zh ? "重新加载" : "Retry loading"}</span>
      </button>
    </span> : <ComposerSelect label="Harness" ariaLabel="Agent harness" value={harness}
      disabled={locked || busy || !options} disabledHint={locked ? (zh ? "在新对话中更换" : "Start a new chat to change") : undefined}
      placeholder={options ? (zh ? "暂无执行器" : "No harness available") : (zh ? "加载中…" : "Loading…")}
      items={[...(locked && value?.harness === "langgraph" ? [{ value: "langgraph", label: "LangGraph" }] : []),
        ...(options?.harnesses || []).map(h => ({ value: h.id, label: h.label, disabled: !h.ready, hint: zh ? "未配置" : "Not configured" }))]}
      onChange={next => onChange({ harness: next, model_id: preferredModel(options?.combinations || [], options?.models || [], next, value?.model_id, options?.shared_default_model) })}/>}
    {value && <ComposerSelect label={zh ? "模型" : "Model"} ariaLabel="Agent LLM" value={value.model_id}
      disabled={locked || busy || !options} disabledHint={locked ? (zh ? "在新对话中更换" : "Start a new chat to change") : undefined}
      placeholder={modelItems.some(m => !m.disabled) ? (zh ? "选择模型" : "Choose a model") : (zh ? "暂无可用模型" : "No models available")}
      items={modelItems}
      onChange={model_id => onChange({ ...value, model_id })}/>}
  </>;
}
