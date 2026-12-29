import { useEffect, useRef, useState } from "react";
import { getChatQuota, type ChatQuota } from "../../lib/api";
import { openQuota, QUOTA_CHANGED, QUOTA_STORAGE_KEY, quotaRetryLabel } from "../../lib/onlineQuota";
import type { ChatMessages } from "./chatMessages";

export function useChatQuota(lang: "en" | "zh", t: ChatMessages) {
  const [chatQuota, setChatQuota] = useState<ChatQuota | null>(null);

  const version = useRef(0);
  async function refreshChatQuota(): Promise<ChatQuota | null> {
    const current = ++version.current;
    try {
      const quota = await getChatQuota();
      if (current === version.current) setChatQuota(quota);
      return quota;
    } catch {
      if (current === version.current) setChatQuota(null);
      return null;
    }
  }

  useEffect(() => {
    const changed = () => { void refreshChatQuota(); };
    window.addEventListener(QUOTA_CHANGED, changed);
    window.addEventListener("focus", changed);
    const onStorage = (event: StorageEvent) => {
      if (event.storageArea === window.localStorage && (event.key === null || event.key === QUOTA_STORAGE_KEY)) changed();
    };
    window.addEventListener("storage", onStorage);
    return () => {
      window.removeEventListener(QUOTA_CHANGED, changed);
      window.removeEventListener("focus", changed);
      window.removeEventListener("storage", onStorage);
    };
  }, []);

  const quotaExhausted = Boolean(chatQuota?.enforced && (chatQuota.remaining ?? 0) <= 0);
  const sendTooltip = chatQuota?.enforced
    ? quotaExhausted
      ? quotaRetryLabel(chatQuota, lang)
      : t.quotaRemaining(chatQuota.remaining ?? 0, chatQuota.limit ?? 3)
    : t.sendMessage;
  const quotaPill = chatQuota?.enforced && (
    <span
      className={`chat-quota-pill${quotaExhausted ? " exhausted" : ""}`}
      role="button" tabIndex={0}
      onClick={() => openQuota()}
      onKeyDown={e => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          openQuota();
        }
      }}
      title={t.quotaPillTitle(chatQuota.remaining ?? 0, chatQuota.limit ?? 3)}
    >
      {quotaExhausted
        ? t.quotaPillExhausted(chatQuota.used ?? 0, chatQuota.limit ?? 3)
        : t.quotaPillLabel(chatQuota.remaining ?? 0, chatQuota.limit ?? 3)}
    </span>
  );

  return { chatQuota, refreshChatQuota, quotaPill, sendTooltip };
}
