import { useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { fetchBundle, fetchDiagnostic, loadNotebook, maxGeneration, parentRuns, stepRequest, submitStep, topics,
  type DecisionReview, type EvidenceRun, type Notebook, type Step, type Topic } from "../lib/researchNotebook";
import "./ResearchNotebook.css";

type Props = {
  sessionId: string;
  local: boolean;
  lang: "zh" | "en";
  backToChat?: string;
};

const roles = { agent: "Agent", scientist: "Scientist", researcher: "Researcher" };

function decisionReason(code: NonNullable<EvidenceRun["decision_reason"]>, lang: "zh" | "en") {
  const say = (en: string, zh: string) => lang === "zh" ? zh : en;
  return {
    gate_no_gain: say("No gain at the initial check.", "初次检验未见增益。"),
    gate_uncertain: say("The initial gain did not clear the uncertainty margin.", "初次检验的增益未超过不确定性阈值。"),
    audit_no_gain: say("The gain did not persist the next year.", "次年复验未保留增益。"),
    journal_sensitive: say("Omitting a single journal could erase the audit gain.", "去掉某一本期刊后，次年复验的增益便消失。"),
    audit_uncertain: say("The audit gain did not clear the uncertainty margin.", "次年复验的增益未超过不确定性阈值。"),
    replicated: say("The gain survived the audit margin and every single-journal exclusion.",
      "次年复验增益超过阈值，且逐一排除单本期刊后仍为正。"),
    credit_gate: say("The adjusted gate score did not exceed zero.", "调整后的初次检验得分未超过零。"),
    credit_audit: say("The adjusted audit score did not exceed zero.", "调整后的次年复验得分未超过零。"),
    credit_gain: say("Neither stage showed a positive gain.", "初次检验和次年复验均未显示正增益。"),
    credit_passed: say("Both adjusted scores passed. At least one stage showed a positive gain.",
      "两阶段调整后的得分均通过，至少一个阶段显示正增益。"),
  }[code];
}

function feedbackSummary(label: NonNullable<EvidenceRun["feedback_label"]>, lang: "zh" | "en") {
  const say = (en: string, zh: string) => lang === "zh" ? zh : en;
  return {
    false_reject: say("The rejected G1 proposal outperformed its parent.", "G1 被拒绝的方案优于当时的基准策略。"),
    false_rollback: say("The G1 proposal that was rolled back outperformed its parent.", "G1 被回滚的方案优于当时的基准策略。"),
    false_accept: say("The accepted G1 proposal underperformed its parent.", "G1 被接受的方案不及当时的基准策略。"),
    correct: say("The comparison supported the G1 decision.", "此次对照支持 G1 的决策。"),
    tie: say("The G1 proposal and its parent tied.", "G1 方案与当时的基准策略表现相同。"),
  }[label];
}

function Diagnostic({ sessionId, lang, run }: Pick<Props, "sessionId" | "lang"> & { run: EvidenceRun }) {
  const say = (en: string, zh: string) => lang === "zh" ? zh : en;
  const [result, setResult] = useState<DecisionReview | null>(null);
  const [status, setStatus] = useState<"idle" | "loading" | "error">("idle");
  const task = useRef<AbortController | null>(null);
  useEffect(() => () => task.current?.abort(), []);

  async function review() {
    if (task.current) return;
    const current = new AbortController();
    task.current = current;
    setStatus("loading");
    const data = await fetchDiagnostic(sessionId, run, current.signal).catch(() => null);
    if (current.signal.aborted) return;
    task.current = null;
    setStatus(data ? "idle" : "error");
    setResult(data);
  }

  if (!result) return <p>
    <button type="button" disabled={status === "loading"} onClick={() => void review()}>
      {status === "loading" ? say("Reviewing…", "正在复核…") : say("Review decision offline", "离线复核决策")}
    </button>
    {status === "error" && <span role="alert">{say(" Unable to verify the original evidence.", " 未能核实原始证据。")}</span>}
  </p>;
  const action = {
    accept: say("Would accept", "将接受"), reject: say("Would reject", "将拒绝"), rollback: say("Would roll back", "将回滚"),
  }[result.action];
  const reason = decisionReason(result.reason, lang);
  return <div role="status">
    <strong>{say("Adaptive review", "自适应规则复核")} · {action}</strong>
    <p>{reason} {say("This checks one round against its original parent. It does not change the recorded decision.",
      "仅用原始上轮策略复核本轮，已记录的决策不变。")}</p>
    <p className="notebook-metrics">
      {say("Margins in standard errors", "阈值（标准误倍数）")} · {result.gate_year} ({result.gate_z.toFixed(2)}) · {result.audit_year} ({result.audit_z.toFixed(2)})
      {" · "}{result.positive_gates ? say(`Earlier gains lost on audit ${result.misses}/${result.positive_gates}`,
        `此前正增益在复验中消失的次数 ${result.misses}/${result.positive_gates}`) : say("No earlier positive gains", "此前无正增益")}
    </p>
  </div>;
}

export function ResearchNotebook({ sessionId, local, lang, backToChat }: Props) {
  const say = (en: string, zh: string) => lang === "zh" ? zh : en;
  const title = say("Research notebook", "研究记录");
  const anchor = "#research-notebook";
  const { hash } = useLocation();
  const dialog = useRef<HTMLDialogElement>(null);
  const [book, setBook] = useState<Notebook | null>(null);
  const [topic, setTopic] = useState<Topic>("review_indexing");
  const [parent, setParent] = useState<string>();
  const [pending, setPending] = useState<Step | "download" | null>(null);
  const [problem, setProblem] = useState("");
  const [reload, setReload] = useState(0);
  const [refreshing, setRefreshing] = useState(false);
  const controller = useRef<AbortController | null>(null);
  const loading = useRef(false);
  const busy = !!book?.runs.some(r => r.status === "running");
  const available = !!book;

  // ChatPage keys the component by the authenticated session. No draft, history,
  // report text or user-entered prompt can become input to a notebook request.
  useEffect(() => {
    const task = new AbortController();
    let timer: number;
    controller.current = task;
    const refresh = async () => {
      setRefreshing(true);
      try {
        const next = await loadNotebook(sessionId, local, task.signal);
        if (task.signal.aborted) return;
        setBook(next);
        if (!backToChat && next?.runs.some(r => r.status === "running")) {
          timer = window.setTimeout(refresh, 5000);
        }
      } catch {
        if (!task.signal.aborted) setBook(null);
      } finally {
        if (!task.signal.aborted) setRefreshing(false);
      }
    };
    void refresh();
    return () => { task.abort(); window.clearTimeout(timer); };
  }, [sessionId, local, reload, backToChat]);

  useEffect(() => {
    if (available && hash === anchor && !dialog.current?.open) dialog.current?.showModal();
  }, [available, hash]);

  if (!book) return null;
  const icon = <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M7 3h12v18H7a3 3 0 0 1-3-3V6a3 3 0 0 1 3-3Zm-3 15a3 3 0 0 1 3-3h12M9 7h6M9 11h4"/>
  </svg>;
  if (backToChat) {
    const label = say("Open the latest chat’s research notebook", "打开最近对话的研究记录");
    return <Link className="notebook-toggle" to={backToChat + anchor} aria-label={label} title={label}>
      {icon}<span>{title}</span>
    </Link>;
  }

  const choices = parentRuns(book.runs, topic);
  const selected = choices.find(r => r.id === parent) ?? (parent === "" ? undefined : choices[0]);
  const history = book.runs.filter(r => r.topic === topic).sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at));
  const hasReport = selected && history.some(r => r.step === "researcher" && r.status === "complete" && r.parent_id === selected.id);
  const actions = {
    agent: say("Summarise evidence", "整理证据"),
    scientist: selected?.step === "scientist" ? say("Revise and test", "修订并复验") : say("Propose and test", "提出并检验猜想"),
    researcher: hasReport ? say("Write another report", "重新生成报告")
      : selected?.step === "scientist" ? say("Write study report", "撰写研究报告") : say("Write evidence review", "撰写证据综述"),
  };
  const statuses = { complete: say("Complete", "完成"), running: say("Running", "运行中"), failed: say("Failed", "失败") };
  const source = (r: string) => r === "desktop" ? say("Desktop", "本机") : say("Free online", "在线免费");
  const runLabel = (r: EvidenceRun) => roles[r.step] + (r.status === "complete" && r.generation ? " G" + r.generation : "")
    + " · " + new Date(r.created_at).toLocaleString(lang) + " · " + r.id.slice(0, 7);
  const inProgress = !!pending || busy || refreshing;

  async function act(action: Step | "download", runId?: string) {
    const signal = controller.current?.signal;
    if (!book || !signal || signal.aborted || loading.current || inProgress) return;
    setProblem(""); loading.current = true; setPending(action);
    try {
      if (action === "download") {
        if (!runId) return;
        const data = await fetchBundle(sessionId, runId, signal);
        if (signal.aborted) return;
        if (!data) throw new Error(say("The file was not a ZIP archive.", "返回的文件不是 ZIP 压缩包。"));
        const link = document.createElement("a");
        link.href = URL.createObjectURL(data);
        link.download = "research-" + runId + ".zip";
        document.body.append(link); link.click(); link.remove();
        window.setTimeout(() => URL.revokeObjectURL(link.href), 1000);
        return;
      }
      const body = stepRequest(book, topic, action, selected?.id || "");
      if (!body) return;
      const run = await submitStep(sessionId, body, signal);
      if (signal.aborted) return;
      if (!run || run.route !== book.route) throw new Error(say("The response did not match this step.", "返回记录与当前步骤不符。"));
      setBook({ ...book, runs: [run, ...book.runs.filter(r => r.id !== run.id)] });
      if (run.step !== "researcher" && run.status !== "failed") setParent(run.id);
      if (run.status === "running") setReload(n => n + 1);
    } catch (error) {
      if (!signal.aborted) {
        const detail = error instanceof Error ? error.message : "";
        setProblem(detail + " " + say("Refresh the history before retrying.", "请先刷新记录，再决定是否重试。"));
      }
    } finally {
      loading.current = false;
      setPending(null);
    }
  }

  return <>
    <button className="notebook-toggle" type="button" aria-haspopup="dialog" title={title}
      aria-label={title} onClick={() => dialog.current?.showModal()}>{icon}<span>{title}</span></button>
    <dialog id="research-notebook" ref={dialog} className="research-notebook" aria-labelledby="notebook-title">
      <header>
        <h2 id="notebook-title">{title}</h2>
        <button type="button" onClick={() => dialog.current?.close()}>{say("Close", "关闭")}</button>
      </header>
      <p>{say("Study published literature metadata using a fixed dataset. Chat messages and files stay out of the analysis.",
        "仅对固定的文献元数据做回顾性分析，不会发送聊天内容或附件。")}</p>
      <div className="notebook-source">{source(book.route)} · {say("Requested model", "请求模型")} {book.model}
        {book.route === "free" && say(" · Each step uses one quota unit.", " · 每次运行扣减 1 次额度。")}</div>
      {(selected ? selected.governor : book.new_governor) === "learning-v1" &&
        <p>{say("Delayed feedback. Only G3 can use the 2021 follow-up on G1. The final year is reserved for evaluation.",
          "延迟反馈规则。仅 G3 可使用 G1 在 2021 年的追踪结果。最终留出年份只用于评估。")}</p>}
      <div className="notebook-fields">
        <label>{say("Topic", "课题")}
          <select id="notebook-topic" value={topic} disabled={!!pending}
            onChange={e => { setTopic(e.target.value as Topic); setParent(undefined); setProblem(""); }}>
            {topics.map(t => <option value={t} key={t}>{t === "review_indexing" ? say("Review indexing", "综述收录") : say("Open access", "开放获取")}</option>)}
          </select>
        </label>
        <label>{say("Build on", "沿用记录")}
          <select id="notebook-parent" value={selected?.id ?? ""} disabled={!choices.length || !!pending}
            onChange={e => setParent(e.target.value)}>
            <option value="">{say("Start from the dataset", "从原始数据开始")}</option>
            {choices.map(r => <option key={r.id} value={r.id}>{runLabel(r)}</option>)}
          </select>
        </label>
      </div>
      <div className="notebook-steps">
        {book.steps.map(step => <button type="button" key={step} data-step={step}
          disabled={inProgress || !stepRequest(book, topic, step, selected?.id || "")}
          onClick={() => void act(step)}><strong>{roles[step]}</strong>{actions[step]}</button>)}
      </div>
      {book.steps.includes("researcher") && !selected && <p>{say("To write a report, select a completed summary or test for this topic.",
        "选择当前课题已完成的证据整理或检验记录，即可生成报告。")}</p>}
      {hasReport && <p>{say("This record already has a report. Download it from the run history.",
        "此记录已有报告，可直接在运行记录中下载。")}</p>}
      {!hasReport && selected?.step === "scientist" && <p>{(selected.generation ?? 0) >= maxGeneration
        ? say("All three rounds are complete. Write a report to evaluate the policies on the held-out year.",
          "三轮检验已完成。生成研究报告，即可在留出的年份上评估各轮策略。")
        : say("Revise the strategy for the next round or write an interim report. The held-out year is scored after three rounds.",
          "可修订策略并进行下一轮检验，也可先生成阶段报告。三轮完成后，报告才会评估留出年份的表现。")}</p>}
      {problem && <p role="alert">{problem}</p>}
      <div role="status">{(pending || busy) && (pending === "download" ? say("Downloading…", "正在下载…") :
        say("Running. This may take a few minutes. You can close the notebook.", "正在运行，可能需要几分钟。可先关闭研究记录。"))}</div>
      <div className="notebook-history">
        <h3>{say("Run history", "运行记录")} ({history.length})</h3>
        <button type="button" disabled={!!pending || refreshing} onClick={() => { setProblem(""); setReload(n => n + 1); }}>{say("Refresh", "刷新")}</button>
      </div>
      {!history.length && <p>{say("Run a step to see its evidence and usage here.", "运行步骤后，可在这里查看证据和用量。")}</p>}
      {history.map((r, i) => <details key={r.id} open={i === 0}>
        <summary>{runLabel(r)} · {statuses[r.status]}</summary>
        <div className="notebook-metrics">{source(r.route)} · {say("Requested model", "请求模型")} {r.model} · {r.total_tokens === null
          ? say("Tokens unavailable", "Token 用量未知") : r.total_tokens.toLocaleString(lang) + " tokens"}
          {r.parent_id && <> · {say("Based on", "基于")} {r.parent_id.slice(0, 7)}</>}
        </div>
        {r.decision && <strong>{r.governor === "adaptive-v1" ? say("Adaptive decision", "自适应策略实际决策")
          : r.governor === "learning-v1" ? say("Delayed feedback rule", "延迟反馈规则决策")
          : say("Recorded decision", "实际决策")} · {lang === "zh" ?
            (r.decision === "accept" ? "接受" : r.decision === "reject" ? "拒绝" : "回滚") : r.decision}</strong>}
        {r.decision_reason && <div className="notebook-metrics">{decisionReason(r.decision_reason, lang)}</div>}
        {r.decision && r.governor === "learning-v1" && !r.feedback_label &&
          <div className="notebook-metrics">{say("No earlier follow-up was available.", "本轮尚无可用的追踪结果。")}</div>}
        {r.feedback_label && <div className="notebook-metrics">
          {r.feedback_year} {say("follow-up", "年追踪")} · {feedbackSummary(r.feedback_label, lang)}
        </div>}
        {r.summary && <p>{r.summary}</p>}
        {r.error && <p role="alert">{r.error}</p>}
        {book.diagnostics && r.step === "scientist" && r.status === "complete" && r.decision
          && (!r.governor || r.governor === "original") &&
          <Diagnostic sessionId={sessionId} lang={lang} run={r} />}
        {r.status !== "running" &&
          <button type="button" disabled={inProgress} onClick={() => void act("download", r.id)}>
            {r.status === "failed" ? say("Download failure record (.zip)", "下载失败记录（ZIP）")
              : r.step === "researcher" ? say("Download report and evidence (.zip)", "下载报告及证据包（ZIP）")
              : say("Download evidence (.zip)", "下载证据包（ZIP）")}</button>}
      </details>)}
    </dialog>
  </>;
}
