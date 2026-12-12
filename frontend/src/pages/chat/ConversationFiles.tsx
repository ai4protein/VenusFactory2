import type { ReactNode } from "react";
import { SessionFilesPanel } from "../../components/SessionFilesPanel";
import { exportChatSessionBundle, getChatSessionAuthHeaders } from "../../lib/api";
import { useLang } from "../../lib/i18n";
import { chatMessages } from "./chatMessages";

type Props = {
  sessionId: string;
  running: boolean;
  goalRunning: boolean;
  setRunning: (busy: boolean) => void;
  setError: (message: string) => void;
  quota: ReactNode;
};

export function ConversationFiles({ sessionId, running, goalRunning, setRunning, setError, quota }: Props) {
  const { t: translate } = useLang();
  const t = translate(chatMessages);
  const busy = running || goalRunning;

  async function exportCurrentSession() {
    if (!sessionId || running) return;
    setError("");
    setRunning(true);
    try {
      await exportChatSessionBundle(sessionId);
    } catch (err) {
      setError(err instanceof Error ? err.message : t.errExportSession);
    } finally {
      setRunning(false);
    }
  }

  return (
    <SessionFilesPanel
      sessionId={sessionId}
      authHeaders={sessionId ? getChatSessionAuthHeaders(sessionId) : undefined}
      liveRefresh={busy}
      pollMs={5000}
      quota={quota}
      actions={
        <button
          type="button"
          className="session-files-toggle chat-export-button"
          onClick={() => void exportCurrentSession()}
          disabled={busy || !sessionId}
          title={t.exportTooltip}
          aria-label={t.export}
        >
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
            <polyline points="7 10 12 15 17 10" />
            <line x1="12" y1="15" x2="12" y2="3" />
          </svg>
        </button>
      }
    />
  );
}
