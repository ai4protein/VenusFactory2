import { useEffect, useLayoutEffect, useMemo, useRef, useState, type UIEvent } from "react";
import type { ChatSnapshot } from "../../lib/api";
import type { ChatMode } from "../../lib/useModelRegistry";
import { chatHistoryWithPending, hasAcceptedTurn, type PendingChatTurn } from "../../lib/pendingChatTurn";

type TimelineView = {
  sessionId: string;
  chatMode: ChatMode;
  researcherMode: boolean;
  snapshot: ChatSnapshot | null;
};

/** Keep optimistic turns and per-session scrolling out of persisted history. */
export function useChatTimeline({ sessionId, chatMode, researcherMode, snapshot }: TimelineView) {
  const [pendingTurn, setPendingTurn] = useState<PendingChatTurn | null>(null);
  const scrollPositions = useRef<Record<string, number>>({});
  const timelineRef = useRef<HTMLDivElement | null>(null);
  const chatLayoutRef = useRef<HTMLDivElement | null>(null);
  useLayoutEffect(() => {
    const timeline = timelineRef.current;
    const layout = chatLayoutRef.current;
    if (!timeline || !layout) return;
    // Keep the composer aligned with content even with non-overlay scrollbars.
    const align = () => layout.style.setProperty(
      "--conversation-scrollbar-gutter", `${timeline.offsetWidth - timeline.clientWidth}px`,
    );
    align();
    const observer = new ResizeObserver(align);
    observer.observe(timeline);
    return () => observer.disconnect();
  }, []);

  const visibleHistory = useMemo(
    () => chatHistoryWithPending(snapshot?.history || [], pendingTurn, sessionId),
    [snapshot?.history, pendingTurn, sessionId],
  );
  useEffect(() => {
    if (pendingTurn?.sessionId === sessionId && hasAcceptedTurn(snapshot?.history || [], pendingTurn)) setPendingTurn(null);
  }, [snapshot?.history, pendingTurn, sessionId]);
  useLayoutEffect(() => {
    const el = timelineRef.current;
    if (el && pendingTurn && chatMode === "science_agent" && !researcherMode) el.scrollTop = el.scrollHeight;
  }, [pendingTurn, chatMode, researcherMode]);
  const lastContentLen = visibleHistory[visibleHistory.length - 1]?.content?.length ?? 0;
  useEffect(() => {
    const el = timelineRef.current;
    if (!el || chatMode === "science_expert" || !visibleHistory.length) return;
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    if (distanceFromBottom < 150) {
      el.scrollTop = el.scrollHeight;
    }
  }, [visibleHistory.length, lastContentLen, chatMode]);

  useLayoutEffect(() => {
    const el = timelineRef.current;
    if (el) el.scrollTop = scrollPositions.current[`${sessionId}:${chatMode}`] ??
      (chatMode === "science_agent" ? el.scrollHeight : 0);
  }, [chatMode, sessionId]);

  function rememberScroll(event: UIEvent<HTMLDivElement>) {
    scrollPositions.current[`${sessionId}:${chatMode}`] = event.currentTarget.scrollTop;
  }

  return { pendingTurn, setPendingTurn, visibleHistory, chatLayoutRef, timelineRef, rememberScroll };
}
