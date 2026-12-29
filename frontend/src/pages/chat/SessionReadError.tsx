import type { readFailure } from "../../lib/responseError";

const messages = {
  zh: {
    denied: "当前访问权限无法打开此对话。",
    missing: "未找到这条对话。请检查链接，或稍后重试。",
    unavailable: "暂时无法加载对话。请检查网络连接后重试。",
    retry: "重新加载", newChat: "新建对话",
  },
  en: {
    denied: "You do not have access to this conversation.",
    missing: "Conversation not found. Check the link or try again later.",
    unavailable: "Could not load this conversation. Check your connection and try again.",
    retry: "Retry", newChat: "New chat",
  },
} as const;

export function SessionReadError({ lang, reason, onRetry, onNewChat }: {
  lang: "en" | "zh";
  reason: ReturnType<typeof readFailure>;
  onRetry: () => void;
  onNewChat: () => void;
}) {
  const t = messages[lang];
  return <div className="session-read-error">
    <p role="alert">{t[reason]}</p>
    <button type="button" onClick={onRetry}>{t.retry}</button>
    <button type="button" onClick={onNewChat}>{t.newChat}</button>
  </div>;
}
