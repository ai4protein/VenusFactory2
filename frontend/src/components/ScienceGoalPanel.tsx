import { browserUuid } from "../lib/browserUuid";
import { publicationEmail } from '../lib/publicationEmail';
import { submissionHistoryRow, type HistoryActivityCallback } from "../lib/optimisticHistory";
import { ScientistWelcome } from "./ScientistWelcome";
import { InteractionCard } from "./InteractionCard";
import type { UserResponse } from "../lib/interactions";
import { answerResearchInteraction } from "../lib/scienceGoals";
import { downloadResearchProject } from "../lib/scienceGoals";
import { submitsComposer } from "../lib/composerKeys";
import { ResearchWorkbench } from "./ResearchWorkbench";
import { goalRunStatus, scienceGoalFeed } from "../lib/scienceGoalFeed";
import { isRunActive } from "../lib/runProgress";
import { RunSpinner } from "./RunSpinner";
import { useResearchDraft } from "../lib/useResearchDraft";
import { isDailyQuotaMessage } from "../lib/onlineQuota";
import { QueueState } from './QueueState';
import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useLang } from "../lib/i18n";
import { goalCatalog, listGoals, createGoal, controlGoal, provideResearchInput, type GoalBudget, type GoalCatalog, type ScienceGoal } from "../lib/scienceGoals";
import { ChatNotice, useDismissibleError } from "./ChatNotice";
import { executionModelItems } from "./ExecutionModelOptions";
import { ComposerSelect } from "./ComposerSelect";
import { useDismissibleDetails } from "../lib/useDismissibleDetails";
import { modelStopText, preferredModel, projectFileListing, restoreScientistExecution } from "../lib/researchUi";
import "./ScienceGoalPanel.css";
import { ResearchInputs } from "./ResearchInputs";
import { ResearchRevision } from "./ResearchRevision";
import type { ResearchAttachment } from "../lib/scienceGoals";

const emptyGoals: ScienceGoal[] = [];
const unfinished = new Set(["preparing", "active", "paused", "interrupted", "waiting_for_input"]);
const harnessNames: Record<string, string> = { "expert-kimi-code": "Kimi Code", "expert-deepseek-harness": "DeepSeek Harness", "expert-codex": "Codex", "expert-claude-code": "Claude Code", langgraph: "LangGraph" };
const statusNames: Record<string, [string, string]> = {
  queued: ["Queued", "排队中"], stopping: ["Stopping", "正在停止"],
  preparing: ["Preparing", "准备中"], active: ["Researching", "研究中"], paused: ["Paused", "已暂停"],
  interrupted: ["Interrupted", "已中断"], waiting_for_input: ["Needs input", "待补充信息"],
  completed: ["Complete", "已完成"], budget_exhausted: ["Run limit reached", "已达到运行上限"],
  cancelled: ["Cancelled", "已取消"], prepare_failed: ["Could not start", "启动失败"],
  running: ["Running", "执行中"], pending: ["Pending", "待执行"], needs_revision: ["Revising", "调整中"], failed: ["Needs attention", "需处理"],
};

export function ScienceGoalPanel({ reviewEnabled, onDraftChange, noticeTarget, readOnly, toolbarTarget, composerTarget, actionsTarget, footerTarget, sessionId, draftRevision = 0, science, busy, ensureSession, onRunning, onChanged, onGoalStatus, onHistoryActivity }: {
  reviewEnabled?: boolean;
  noticeTarget: HTMLElement | null; readOnly: boolean; toolbarTarget: HTMLElement | null; composerTarget: HTMLElement | null; actionsTarget: HTMLElement | null; footerTarget: HTMLElement | null; sessionId: string; draftRevision?: number; science: boolean; busy: boolean; ensureSession: () => Promise<string>;
  onDraftChange?: (editing: boolean) => void;
  onRunning: (running: boolean) => void; onChanged: (sid: string) => void | Promise<void>;
  onHistoryActivity: HistoryActivityCallback;
  onGoalStatus: (sid: string, status: string) => void;
}) {
  const { lang } = useLang(); const zh = lang === "zh";
  const formId = useId();
  const goalLabel = (goal: ScienceGoal) => {
    const status = goalRunStatus(goal);
    if (status !== goal.status) return label(status);
    return goal.stop_reason ? modelStopText(goal.stop_reason, lang).title : label(goal.status);
  };
  const settingsRef = useRef<HTMLDetailsElement>(null);
  useDismissibleDetails(settingsRef, science);
  const say = (en: string, cn: string) => zh ? cn : en;
  const label = (value: string) => statusNames[value]?.[zh ? 1 : 0] || value;
  const [catalog, setCatalog] = useState<GoalCatalog | null>(null);
  const [snapshot, setSnapshot] = useState<{ sid: string; goals: ScienceGoal[] } | null>(null);
  const goals = snapshot?.sid === sessionId ? snapshot.goals : emptyGoals;
  const loaded = !sessionId || snapshot?.sid === sessionId;
  const feed = useRef<{ sid: string; view: ReturnType<typeof scienceGoalFeed> } | null>(null);
  const [draft, setDraft] = useResearchDraft("scientist:" + (sessionId || "draft"), {
    objective: "", attachments: [] as ResearchAttachment[], reply: "",
    execution: { harness: "", model_id: "" },
    budget: null as GoalBudget | null,
  });
  const { objective, attachments, reply, execution } = draft;
  const budget = draft.budget ?? catalog?.default_budget ?? { max_cycles: 8, model_calls: 192, tool_calls: 96, wall_seconds: 7200 };
  const setObjective = (objective: string) => setDraft(d => ({ ...d, objective }));
  const setAttachments = (attachments: ResearchAttachment[]) => setDraft(d => ({ ...d, attachments }));
  const setReply = (reply: string) => setDraft(d => ({ ...d, reply }));
  const setExecution = (value: typeof execution | ((old: typeof execution) => typeof execution)) => setDraft(d => ({ ...d, execution: typeof value === "function" ? value(d.execution) : value }));
  const setBudget = (budget: GoalBudget) => setDraft(d => ({ ...d, budget }));
  const lastDraftRevision = useRef(draftRevision);
  useEffect(() => {
    if (lastDraftRevision.current === draftRevision) return;
    lastDraftRevision.current = draftRevision;
    setDraft(d => ({ ...d, objective: "", attachments: [], reply: "" })); setError("");
  }, [draftRevision]);
  const [uploading, setUploading] = useState(false);
  const actionLocks = useRef(new Set<string>());
  const [pendingSessions, setPendingSessions] = useState(() => new Set<string>());
  const pending = pendingSessions.has(sessionId);
  useLayoutEffect(() => {
    if (science && !sessionId) onDraftChange?.(Boolean(objective || attachments.length || pending || uploading));
  }, [science, sessionId, objective, attachments.length, pending, uploading, onDraftChange]);
  function setPending(sid: string, value: boolean) {
    if (value) actionLocks.current.add(sid);
    else actionLocks.current.delete(sid);
    setPendingSessions(new Set(actionLocks.current));
  }
  const [error, setError, dismissError] = useDismissibleError();
  const callbacks = useRef({ onRunning, onChanged, onGoalStatus, onHistoryActivity });
  callbacks.current = { onRunning, onChanged, onGoalStatus, onHistoryActivity };
  const currentSession = useRef(sessionId); currentSession.current = sessionId;

  function applyGoals(sid: string, next: ScienceGoal[]) {
    if (currentSession.current !== sid) return;
    setSnapshot({ sid, goals: next });
    callbacks.current.onRunning(next.some(g => isRunActive(goalRunStatus(g))));
    callbacks.current.onGoalStatus(sid, goalRunStatus(next.find(g => g.worker_alive || g.status === "active") || next[0]));
  }
  useEffect(() => {
    if (!science || readOnly || catalog) return;
    let alive = true;
    goalCatalog().then(c => {
      if (!alive) return; setCatalog(c);

    }).catch(e => { if (alive) setError(e.message); });
    return () => { alive = false; };
  }, [science, readOnly, catalog]);
  const currentGoal = goals.find(g => g.worker_alive || g.status === "active") || goals.find(g => unfinished.has(g.status));
  const active = Boolean(currentGoal);
  useEffect(() => {
    if (!science || readOnly || active || !loaded || !catalog?.execution) return;
    const selection = restoreScientistExecution(execution, catalog.execution);
    if (selection !== execution) setExecution(selection);
  }, [science, readOnly, active, loaded, catalog, sessionId, execution.harness, execution.model_id]);
  useEffect(() => {
    setSnapshot(null);
    setError("");
    callbacks.current.onRunning(false);
    if (!sessionId || !science) return;
    const view = scienceGoalFeed(
      () => listGoals(sessionId),
      next => applyGoals(sessionId, next),
      error => setError(error.message),
      readOnly,
    );
    feed.current = { sid: sessionId, view };
    window.addEventListener("focus", view.refresh);
    window.addEventListener("online", view.refresh);
    document.addEventListener("visibilitychange", view.refresh);
    void view.refresh();
    return () => {
      view.stop();
      feed.current = null;
      window.removeEventListener("focus", view.refresh);
      window.removeEventListener("online", view.refresh);
      document.removeEventListener("visibilitychange", view.refresh);
    };
  }, [sessionId, science, readOnly]);

  useEffect(() => {
    const goal = goals.find(g => unfinished.has(g.status));
    const model = catalog?.execution?.models.find(m => m.model === goal?.execution?.model && m.provider === goal?.execution?.provider);
    if (goal?.execution && model) setExecution(previous => previous.harness === goal.execution!.harness && previous.model_id === model.id ? previous : { harness: goal.execution!.harness, model_id: model.id });
  }, [goals, catalog]);

  function committed(sid: string, goal: ScienceGoal) {
    if (currentSession.current === sid && feed.current?.sid === sid) feed.current.view.commit(goal);
    else callbacks.current.onGoalStatus(sid, goalRunStatus(goal));
    // The mutation already succeeded. History refresh is independent and retries
    // on focus, so a slow or failed read must never lock the composer.
    void Promise.resolve(callbacks.current.onChanged(sid)).catch(() => {});
  }
  async function start() {
    if (actionLocks.current.has(sessionId)) return;
    let sid = sessionId;
    setPending(sid, true); setError("");
    const activityKey = browserUuid(), activityDate = Date.now();
    const showActivity = (sid: string) => callbacks.current.onHistoryActivity(activityKey, submissionHistoryRow("science_expert", activityKey, objective, sid, activityDate));
    showActivity(sessionId);
    const spec = { objective: objective.trim(), budget, execution, attachments: attachments.map(f => f.id) };
    try {
      sid = await ensureSession();
      if (sid !== sessionId) {
        setPending(sessionId, false);
        setPending(sid, true);
      }
      showActivity(sid);
      const key = `vf2_goal_pending_${sid}`; const serialized = JSON.stringify(spec);
      let previous: { spec: string; id: string } | null = null;
      try { previous = JSON.parse(sessionStorage.getItem(key) || "null"); } catch { /* New request. */ }
      const id = previous?.spec === serialized ? previous.id : browserUuid();
      sessionStorage.setItem(key, JSON.stringify({ spec: serialized, id }));
      const created = await createGoal(sid, spec, id);
      sessionStorage.removeItem(key);
      if (currentSession.current === sid) { setObjective(""); setAttachments([]); }
      committed(sid, created);
    } catch (e) {
      if (currentSession.current === sid) setError((e as Error).message);
    } finally {
      callbacks.current.onHistoryActivity(activityKey, null);
      setPending(sid, false);
    }
  }
  async function changeGoal(send: () => Promise<ScienceGoal>, clearReply = false) {
    if (actionLocks.current.has(sessionId)) return;
    setPending(sessionId, true);
    setError("");
    try {
      const updated = await send();
      if (clearReply && currentSession.current === sessionId) { setReply(""); setAttachments([]); }
      committed(sessionId, updated);
    } catch (e) {
      if (currentSession.current === sessionId) setError((e as Error).message);
    } finally {
      setPending(sessionId, false);
    }
  }
  function control(id: string, action: "pause" | "resume" | "cancel") {
    return changeGoal(() => controlGoal(sessionId, id, action));
  }
  function answerInteraction(id: string, response: UserResponse) {
    return changeGoal(() => answerResearchInteraction(sessionId, id, response));
  }
  function answer(id: string) {
    return changeGoal(() => provideResearchInput(sessionId, id, reply.trim(), undefined, attachments.map(f => f.id)), true);
  }
  const [downloading, setDownloading] = useState("");
  async function downloadProject(id: string, format: "zip" | "report") {
    setDownloading(id + format); setError("");
    try { await downloadResearchProject(sessionId, id, format); }
    catch (e) { if (currentSession.current === sessionId) setError((e as Error).message); }
    finally { setDownloading(""); }
  }
  const awaitingInteraction = Boolean(currentGoal?.research?.pending_interaction);

  if (!science) return null;
  const choices = catalog?.execution?.combinations || [];
  const modelItems = executionModelItems(catalog?.execution?.models || [], choices, execution.harness, zh, false);
  const ready = choices.some(c => c.harness === execution.harness && c.model_id === execution.model_id && c.ready);
  const canStart = !active && !uploading && !pending && !busy && loaded && ready && objective.trim().length >= 5;
  const executionControls = (
      <div className="scientist-execution-controls">
        <ComposerSelect label="Harness" ariaLabel="Scientist harness" value={execution.harness} disabled={pending || busy || active || !catalog}
          placeholder={say("Loading…", "加载中…")}
          items={(catalog?.execution?.harnesses || []).map(h => ({ value: h.id, label: harnessNames[h.id] || h.id, disabled: !choices.some(c => c.harness === h.id && c.ready), hint: say("Not configured", "未配置") }))}
          onChange={harness => setExecution({ harness, model_id: preferredModel(choices, catalog?.execution?.models || [], harness, execution.model_id, catalog?.execution?.default.model_id) })}/>
        <ComposerSelect label={say("Model", "模型")} ariaLabel="Scientist model" helpText={say("API response times vary. Please allow some time for a response.", "根据API反馈速度不一可能需要耐心等待")} value={execution.model_id} disabled={pending || busy || active || !catalog}
          placeholder={modelItems.some(m => !m.disabled) ? say("Choose a model", "选择模型") : say("No models available", "暂无可用模型")}
          items={modelItems}
          onChange={model_id => setExecution({ ...execution, model_id })}/>
      </div>
  );
  const canReply = !!currentGoal && !busy && !pending && !uploading && !awaitingInteraction && (!!reply.trim() || attachments.length > 0);
  function submit() {
    if (canReply && currentGoal) void answer(currentGoal.id);
    else if (canStart) void start();
  }
  const composerForm = <form id={formId} className="scientist-goal-form" onSubmit={e => { e.preventDefault(); submit(); }}>
      <div className="composer-textarea-wrap"><textarea aria-label={say("Research goal", "研究目标")} rows={4} onKeyDown={e => { if (submitsComposer({ key: e.key, shiftKey: e.shiftKey, altKey: e.altKey, isComposing: e.nativeEvent.isComposing, keyCode: e.nativeEvent.keyCode })) { e.preventDefault(); submit(); } }} minLength={active ? 0 : 5} maxLength={8000} value={active ? reply : objective} disabled={pending || busy || awaitingInteraction} onChange={e => active ? setReply(e.target.value) : setObjective(e.target.value)} placeholder={active ? say("Add a direction or adjust the plan…", "补充方向，或说明你想怎样调整计划…") : say("Describe the problem and how you will measure success. Attach data or papers if available.", "描述研究问题和评估标准，可附上数据或论文。")}/></div>
      {<ResearchInputs sessionId={sessionId} draftRevision={draftRevision} ensureSession={ensureSession} value={attachments} onChange={setAttachments} onBusy={setUploading} buttonTarget={actionsTarget} transferTarget={composerTarget?.closest<HTMLElement>(".composer")} disabled={pending || busy || !catalog}/>}
    </form>;
  const footer = !active ? <><details ref={settingsRef} className="research-settings"><summary>{say("Run settings", "运行设置")}</summary><div className="research-settings-popover"><div className="research-settings-heading"><strong>{say("Run settings", "运行设置")}</strong><button type="button" aria-label={say("Close run settings", "关闭运行设置")} onClick={() => { if (settingsRef.current) { settingsRef.current.open = false; settingsRef.current.querySelector("summary")?.focus(); } }}>×</button></div><div className="goal-options goal-options-pair"><label>{say("Maximum iterations", "最多迭代轮数")}<input type="number" min={1} max={catalog?.maximum_budget?.max_cycles || 32} value={budget.max_cycles} onChange={e => { const n = Math.max(1, Math.min(catalog?.maximum_budget?.max_cycles || 32, Number(e.target.value) || 1)); setBudget({ ...budget, max_cycles: n, model_calls: Math.min(n * 24, catalog?.maximum_budget?.model_calls || 768), tool_calls: Math.min(n * 12, catalog?.maximum_budget?.tool_calls || 384) }); }}/></label><label>{say("Time limit (hours)", "运行时长（小时）")}<input type="number" min={0.25} step={0.25} max={(catalog?.maximum_budget?.wall_seconds || 2419200) / 3600} value={budget.wall_seconds / 3600} onChange={e => setBudget({ ...budget, wall_seconds: Math.max(900, Math.min(catalog?.maximum_budget?.wall_seconds || 2419200, (Number(e.target.value) || 0.25) * 3600)) })}/></label></div></div></details><span>{say("Enter to send · Shift + Enter for a new line", "Enter 发送 · Shift + Enter 换行")}</span></> : <span>{currentGoal ? label(currentGoal.status) : ""}</span>;
  return <><section className="science-goal-panel" aria-label={say("Scientist research goals", "科学家研究目标")}>
    {error && !isDailyQuotaMessage(error) && noticeTarget && createPortal(<ChatNotice message={error} lang={lang} onDismiss={dismissError} />, noticeTarget)}
    {science && ((!readOnly && !catalog) || !loaded) && <p role="status">{say("Loading research…", "正在恢复研究…")}</p>}
    {readOnly && <p className="goal-note">{say("Read-only history. Run Scientist in a local deployment.", "历史研究可供查阅。请在本地部署中运行 Scientist。")}</p>}
    {!readOnly && (!sessionId || (loaded && !goals.length)) && <ScientistWelcome lang={lang} disabled={pending || busy || uploading} onExample={prompt => { setObjective(prompt); composerTarget?.querySelector<HTMLTextAreaElement>("textarea")?.focus(); }}/>}
    {goals.map(g => <article className="science-goal-card" key={g.id}>
      <div className="goal-heading"><span className={`goal-status goal-status-${goalRunStatus(g)}`}>{isRunActive(goalRunStatus(g)) && <RunSpinner lang={lang}/>} {goalLabel(g)}</span><small>{say("RSI iteration", "RSI 迭代")} {g.research?.live?.phase?.episode || g.cycles?.length || 0}</small></div>
      <QueueState queue={g.queue}/><h3>{g.objective.length > 120 ? (g.research?.plan?.summary || g.objective).slice(0,120) + "…" : g.objective}</h3>
      {g.objective.length > 120 && <details className="research-original-goal"><summary>{say("Original goal", "原始目标")}</summary><p>{g.objective}</p></details>}
      <ResearchWorkbench goal={g} sessionId={sessionId} lang={lang} reviewEnabled={reviewEnabled && !readOnly && loaded}/>
      {g.project && <section className="research-project" aria-label={say("Research project", "研究项目")}>
        <div><strong>{say("Research project", "研究项目")}</strong><span>{projectFileListing(g.project, g.project.files?.length ?? 0).total} {say("files", "个文件")} · {goalLabel(g)}</span></div>
        <div className="research-project-actions">
          <button type="button" disabled={!!downloading || g.worker_alive} onClick={() => void downloadProject(g.id, "zip")}>{say("Download project (.zip)", "下载项目 (.zip)")}</button>
          <button type="button" disabled={!!downloading} onClick={() => void downloadProject(g.id, "report")}>{say("Research report", "研究报告")}</button>
        </div>

      </section>}
      {!g.research?.execution_blocker && !g.research?.last_review && !!g.cycles?.length && g.cycles[g.cycles.length - 1].status === "failed" && <p className="goal-note">{g.cycles[g.cycles.length - 1].summary}</p>}
      {g.sc_review && <details className="research-review-summary" open>
        <summary>SC · {say("Iteration", "轮次")} {g.sc_review.cycle} · {g.sc_review.decision === "needs_revision" ? say("Revision requested", "退回修订") : say("Ready for host validation", "提交系统验证")}</summary>
        <p>{g.sc_review.summary}</p>
        {g.sc_review.issues.length > 0 && <ul>{g.sc_review.issues.map((issue, i) => <li key={i}>{issue}</li>)}</ul>}
      </details>}
      {g.research?.last_review && g.research.last_review.summary !== g.sc_review?.summary && <details className="research-review-summary"><summary>{say("Latest review", "最近一次审阅")}</summary><p>{g.research.last_review.summary}</p></details>}
      {!!g.research?.capabilities?.length && <div className="goal-capabilities"><h4>{say("Reusable capabilities", "可复用能力")}</h4>{g.research.capabilities.map(c => <p key={c.id}>{c.name}</p>)}</div>}
      {!readOnly && g.driver === "autonomous_research.v1" && unfinished.has(g.status) && <>{!g.research?.pending_interaction && !!g.research?.questions?.length && <ul className="research-questions">{g.research.questions.map((q, i) => <li key={i}>{q}</li>)}</ul>}{g.research?.pending_interaction ? <InteractionCard key={g.research.pending_interaction.id} interaction={g.research.pending_interaction} sessionId={sessionId} disabled={pending || g.worker_alive} onSubmit={response => answerInteraction(g.id, response)}/> : <ResearchRevision goal={g} sessionId={sessionId} onSaved={goal => committed(sessionId, goal)}/>}</>}
      <div className="goal-actions">
        {!readOnly && g.status === "active" && <button type="button" disabled={pending} onClick={() => void control(g.id, "pause")}>{say("Pause", "暂停")}</button>}
        {!readOnly && ["paused", "interrupted"].includes(g.status) && <button type="button" disabled={pending || g.worker_alive} onClick={() => void control(g.id, "resume")}>{say("Resume", "继续")}</button>}
        {!readOnly && unfinished.has(g.status) && <button type="button" disabled={pending} onClick={() => void control(g.id, "cancel")}>{say("End research", "结束研究")}</button>}
        {g.status === "completed" && (!!g.research?.capabilities?.length || g.code_step?.registered) && <a href={publicationEmail(g.objective || "Scientist model", g.id)}>{say("Request publication by email", "邮件申请上架")}</a>}
      </div>
    </article>)}

  </section>
    {!readOnly && toolbarTarget && createPortal(executionControls, toolbarTarget)}
    {!readOnly && composerTarget && createPortal(composerForm || <div className="composer-textarea-wrap"><textarea rows={4} disabled aria-label={say("Research goal", "研究目标")} value={goals.find(g => unfinished.has(g.status) || g.worker_alive)?.objective || ""} placeholder={say("Loading research…", "正在加载研究…")}/></div>, composerTarget)}
    {!readOnly && footerTarget && createPortal(footer, footerTarget)}
    {!readOnly && actionsTarget && catalog && createPortal(
      <button type="submit" form={formId} className="composer-icon-btn composer-send-btn" disabled={!canReply && !canStart}
        title={pending ? say("Starting…", "启动中…") : active ? say("Update research", "更新研究") : say("Start research", "开始研究")}
        aria-label={pending ? say("Starting…", "启动中…") : active ? say("Update research", "更新研究") : say("Start research", "开始研究")}>
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M12 19V5"/><path d="M5 12l7-7 7 7"/></svg>
      </button>, actionsTarget)}
  </>;
}
