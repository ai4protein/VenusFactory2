import { useEffect, useId, useState } from "react";
import { CHAT_MODE_LABELS, type WorkspaceChatMode } from "../lib/unifiedChatHistory";
import { ChatModeIcon } from "./ChatModeIcon";
import { LangLink } from "./LangLink";
import "./NewChatStart.css";

const modes: WorkspaceChatMode[] = ["science_agent", "science_expert", "researcher"];
const copy = {
  science_agent: { title: ["What would you like to explore?", "想研究什么问题？"], hint: ["Ask about a protein, analyze data or find a tool.", "查询蛋白质信息、分析数据或检索文献。"] },
  science_expert: { title: ["What is your research goal?", "你的研究目标是什么？"], hint: ["Plan experiments, review the evidence and refine your method.", "规划实验，审查证据，逐轮改进研究方法。"] },
  researcher: { title: ["Which protein would you like to study?", "你想研究哪种蛋白质？"], hint: ["Explore the evidence and build an in-depth report.", "汇总文献与数据库证据，生成带引用的研究报告。"] },
};

export function NewChatStart({ mode, lang, scientistAvailable, scientistIntro, onChange }: {
  mode: WorkspaceChatMode; lang: string; scientistAvailable: boolean; scientistIntro?: boolean; onChange: (mode: WorkspaceChatMode) => void;
}) {
  const language = lang === "zh" ? 1 : 0;
  const available = modes.filter(item => item !== "science_expert" || scientistAvailable);
  const tipId = useId();
  const [tip, setTip] = useState<"pointer" | "keyboard" | "touch" | null>(null);
  useEffect(() => {
    if (!tip) return;
    const escape = (event: KeyboardEvent) => { if (event.key === "Escape") setTip(null); };
    const timeout = tip === "touch" ? window.setTimeout(() => setTip(null), 2400) : undefined;
    document.addEventListener("keydown", escape);
    return () => { window.clearTimeout(timeout); document.removeEventListener("keydown", escape); };
  }, [tip]);

  return <section className="new-chat-start" lang={lang} aria-label={language ? "开始新对话" : "Start a new chat"}>
    <div className="new-chat-emblem" aria-hidden="true">
      <ChatModeIcon mode={mode} decorative illustrated />
    </div>
    <h1>{copy[mode].title[language]}</h1>
    <div className="new-chat-mode-options" role="radiogroup" aria-label={language ? "对话模式" : "Chat mode"}
      onFocus={event => { if (!scientistAvailable && event.target.matches(":focus-visible")) setTip("keyboard"); }}
      onBlur={() => { if (tip === "keyboard") setTip(null); }}>
      {modes.map(value => {
        const disabled = !available.includes(value);
        const choice = <button key={value} type="button" role="radio" aria-checked={mode === value}
          disabled={disabled} aria-describedby={disabled ? tipId : undefined}
          aria-label={CHAT_MODE_LABELS[value]} tabIndex={mode === value ? 0 : -1}
          onClick={() => { if (value !== mode) onChange(value); }}
          onKeyDown={event => {
            if (!["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Home", "End"].includes(event.key)) return;
            event.preventDefault();
            const index = available.indexOf(value);
            const count = available.length;
            const next = event.key === "Home" ? 0 : event.key === "End" ? count - 1 : (index + (["ArrowLeft", "ArrowUp"].includes(event.key) ? -1 : 1) + count) % count;
            const buttons = event.currentTarget.parentElement?.querySelectorAll<HTMLButtonElement>('button[role="radio"]:enabled');
            buttons?.[next]?.focus(); onChange(available[next]);
          }}>
          <ChatModeIcon mode={value} decorative illustrated={mode === value} /><span>{CHAT_MODE_LABELS[value]}</span>
        </button>;
        if (!disabled) return choice;
        // Native disabled buttons cannot be activated or focused. The wrapper
        // provides the same availability cue to pointer and touch users.
        return <span key={value} className="new-chat-disabled"
          onPointerEnter={e => { if (e.pointerType !== "touch") setTip("pointer"); }}
          onPointerLeave={() => { if (tip === "pointer") setTip(null); }}
          onPointerDownCapture={e => { if (e.pointerType === "touch") setTip("touch"); }}
          onPointerCancel={() => setTip(null)}>
          {choice}
          <span className="new-chat-local-tip" role="tooltip" id={tipId} hidden={!tip}>
            {language ? "仅限本地" : "Local only"}
          </span>
        </span>;
      })}
    </div>
    {scientistIntro ? <p className="new-chat-local">
      {language ? "Scientist 仅在本地运行。你可以在这里向 Agent 咨询研究方案，或" :
        "Scientist runs locally. Ask Agent about a research plan here, or "}
      <LangLink to="/manual/scientist">{language ? "查看本地使用指南" : "read the local guide"}</LangLink>{language ? "。" : "."}
    </p> : <p>{copy[mode].hint[language]}</p>}
  </section>;
}
