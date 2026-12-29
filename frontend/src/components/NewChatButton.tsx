import { SidebarIcon } from "./SidebarIcon";
import { browserUuid } from "../lib/browserUuid";
import { useCallback, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { warmPage } from "../lib/pageLoaders";
import { newChatLocation, OPEN_NEW_CHAT } from "../lib/unifiedChatHistory";

export function NewChatButton({ lang, onNavigate }: { lang: string; onNavigate: () => void }) {
  const navigate = useNavigate();
  const label = lang === "zh" ? "新对话" : "New Chat";
  const start = useCallback(() => {
    navigate(newChatLocation(lang, "science_agent", browserUuid()));
    onNavigate();
  }, [lang, navigate, onNavigate]);
  useEffect(() => {
    window.addEventListener(OPEN_NEW_CHAT, start);
    return () => window.removeEventListener(OPEN_NEW_CHAT, start);
  }, [start]);
  return <button type="button" className="app-sidebar-link app-sidebar-new" aria-label={label} title={label}
    onPointerEnter={() => warmPage("ChatPage")} onFocus={() => warmPage("ChatPage")} onClick={start}>
    <SidebarIcon name="newChat"/>
    <span>{label}</span>
  </button>;
}
