import type { KeyboardEvent } from "react";
import { useLang } from "../../lib/i18n";
import type { ChatMessages } from "./chatMessages";

type InputProps = {
  value: string;
  onChange: (message: string) => void;
  onSend: () => void;
  disabled: boolean;
  placeholder: string;
};

export function AgentInput({ value, onChange, onSend, disabled, placeholder }: InputProps) {
  const { lang } = useLang();

  function onComposerKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key !== "Enter") return;
    // Keep Shift+Enter for newline; ignore IME composition Enter.
    if (e.shiftKey || e.nativeEvent.isComposing) return;
    e.preventDefault();
    onSend();
  }

  return (
    <div className="composer-textarea-wrap">
      <textarea
        rows={4}
        aria-label={lang === "zh" ? "消息" : "Message"}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onKeyDown={onComposerKeyDown}
        placeholder={placeholder}
        disabled={disabled}
      />
    </div>
  );
}

type SubmitProps = {
  agentWorking: boolean;
  disabled: boolean;
  sendTooltip: string;
  t: ChatMessages;
  onSend: () => void;
  onStop: () => void;
};

export function AgentSubmit({ agentWorking, disabled, sendTooltip, t, onSend, onStop }: SubmitProps) {
  if (agentWorking) {
    return (
      <button
        type="button"
        className="composer-icon-btn composer-stop-btn"
        onClick={onStop}
        title={t.stopTooltip}
        aria-label={t.stop}
      >
        <span className="composer-stop-square" aria-hidden="true" />
      </button>
    );
  }

  return (
    <button
      type="button"
      className="composer-icon-btn composer-send-btn"
      onClick={onSend}
      disabled={disabled}
      title={sendTooltip}
      aria-label={t.sendTooltipShort}
    >
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M12 19V5" />
        <path d="M5 12l7-7 7 7" />
      </svg>
    </button>
  );
}
