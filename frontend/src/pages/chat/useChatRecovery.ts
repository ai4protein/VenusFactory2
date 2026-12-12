import { useEffect, useRef, useState } from "react";
import type { ChatSnapshot } from "../../lib/api";
import type { ChatMode } from "../../lib/useModelRegistry";

type RecoveryView = {
  sessionId: string;
  chatMode: ChatMode;
  researcherMode: boolean;
  snapshot: ChatSnapshot | null;
  stopStream: () => void;
  refreshCurrentSession: (id: string, options: { syncComposer: false }) => Promise<void>;
};

type SessionReader = Pick<RecoveryView, "sessionId" | "stopStream" | "refreshCurrentSession"> & {
  abortRef: { current: AbortController | null };
  runningRef: { current: boolean };
  snapshotRef: { current: ChatSnapshot | null };
  setRunning: (running: boolean) => void;
};

const hasLiveThinking = (snap: ChatSnapshot | null) => {
  const hist = snap?.history || [];
  return hist.some(
    (h) =>
      h.kind === "thinking" ||
      h.phase === "thinking" ||
      /preparing clarification|准备澄清|analyzing your request|分析你的请求/i.test(
        h.content || ""
      )
  );
};

const isSettled = (status: string) => {
  const s = status.toLowerCase();
  return (
    !s ||
    s === "stopped" ||
    s === "completed" ||
    s === "error" ||
    s === "planning_failed" ||
    s === "execution_failed" ||
    s.startsWith("waiting_")
  );
};

/** Restore a detached conversation without interrupting a live reader on timer ticks. */
export function watchChatSession({
  sessionId, snapshotRef, runningRef, abortRef, setRunning, stopStream, refreshCurrentSession,
}: SessionReader) {
  let cancelled = false;
  let ticks = 0;
  let pulling = false;

  const pull = (force = false) => {
    // Interval sync skips while a live SSE owns the UI; focus/bfcache
    // must force-refresh even if a frozen mount left running=true.
    // Never syncComposer — polling must not overwrite Expert/Agent toggle.
    if (cancelled || pulling || document.visibilityState === "hidden" || (!force && runningRef.current)) return;
    pulling = true;
    void refreshCurrentSession(sessionId, { syncComposer: false }).catch(() => {
      /* transient */
    }).finally(() => { pulling = false; });
  };

  pull(true);

  const onFocus = () => pull(true);
  const onVisible = () => {
    if (document.visibilityState === "visible") pull(true);
  };
  const onPageShow = (ev: PageTransitionEvent) => {
    // Back-forward cache restores the old React tree without remounting —
    // clear a zombie "running" flag so the UI can rejoin the checkpoint.
    if (ev.persisted) {
      abortRef.current?.abort();
      setRunning(false);
      stopStream();
      abortRef.current = null;
    }
    pull(true);
  };
  window.addEventListener("focus", onFocus);
  document.addEventListener("visibilitychange", onVisible);
  window.addEventListener("pageshow", onPageShow);

  const id = window.setInterval(() => {
    ticks += 1;
    const snap = snapshotRef.current;
    const status = String(snap?.status || "");
    const needsSync = !isSettled(status) || hasLiveThinking(snap);
    // Always burst a few times after mount (race with background save).
    if (needsSync || ticks <= 2) pull(false);
    if (!needsSync && ticks > 2) {
      window.clearInterval(id);
    }
  }, 3000);

  return () => {
    cancelled = true;
    window.clearInterval(id);
    window.removeEventListener("focus", onFocus);
    document.removeEventListener("visibilitychange", onVisible);
    window.removeEventListener("pageshow", onPageShow);
  };
}

export function useChatRecovery({
  sessionId, chatMode, researcherMode, snapshot, stopStream, refreshCurrentSession,
}: RecoveryView) {
  const [running, setRunning] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const viewMounted = useRef(true);
  const snapshotRef = useRef<ChatSnapshot | null>(null);
  const runningRef = useRef(false);

  // Leaving Chat (other routes / remount) must detach the SSE reader so a
  // new mount can poll fresh state. Backend keeps the graph running.
  useEffect(() => {
    viewMounted.current = true;
    return () => {
      viewMounted.current = false;
      abortRef.current?.abort();
      abortRef.current = null;
    };
  }, []);

  useEffect(() => {
    snapshotRef.current = snapshot;
  }, [snapshot]);
  useEffect(() => {
    runningRef.current = running;
  }, [running]);

  useEffect(() => {
    if (!sessionId || researcherMode || chatMode !== "science_agent") return;
    return watchChatSession({
      sessionId, snapshotRef, runningRef, abortRef, setRunning, stopStream, refreshCurrentSession,
    });
    // Rebind only on navigation. Rebinding on stream updates would start another fetch.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessionId, chatMode, researcherMode]);

  return { running, setRunning, abortRef, runningRef, snapshotRef, viewMounted };
}
