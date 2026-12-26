import { useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { fetchBundle, loadNotebook, maxGeneration, parentRuns, stepRequest, submitStep, topics,
  type EvidenceRun, type Notebook, type Step, type Topic } from "../lib/researchNotebook";
import "./ResearchNotebook.css";

type Props = {
  sessionId: string;
  local: boolean;
  lang: "zh" | "en";
  backToChat?: string;
};

const roles = { agent: "Agent", scientist: "Scientist", researcher: "Researcher" };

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
        {r.decision && <strong>{say("Decision", "决策")} · {r.decision}</strong>}
        {r.summary && <p>{r.summary}</p>}
        {r.error && <p role="alert">{r.error}</p>}
        {r.status !== "running" &&
          <button type="button" disabled={inProgress} onClick={() => void act("download", r.id)}>
            {r.status === "failed" ? say("Download failure record (.zip)", "下载失败记录（ZIP）")
              : r.step === "researcher" ? say("Download report and evidence (.zip)", "下载报告及证据包（ZIP）")
              : say("Download evidence (.zip)", "下载证据包（ZIP）")}</button>}
      </details>)}
    </dialog>
  </>;
}
