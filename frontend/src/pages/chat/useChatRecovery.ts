import { useEffect, useRef, useState } from "react";
import { isChatStreamBoundary } from "../../lib/chatStreamState";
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

/** Restore a detached conversation without interrupting a live reader on timer ticks. */
export function watchChatSession({
  sessionId, snapshotRef, runningRef, abortRef, setRunning, stopStream, refreshCurrentSession,
}: SessionReader) {
  let cancelled = false;
  let pulling = false;
  let missingReads = 0;

  const pull = () => {
    // The stream owns the view even if React has not yet committed its busy state.
    if (cancelled || pulling || document.visibilityState === "hidden" || abortRef.current || runningRef.current) return;
    if (!snapshotRef.current) missingReads++;
    pulling = true;
    void refreshCurrentSession(sessionId, { syncComposer: false }).catch(() => {
      /* transient */
    }).finally(() => { pulling = false; });
  };

  pull();

  const onFocus = pull;
  const onVisible = () => {
    if (document.visibilityState === "visible") pull();
  };
  const onPageShow = (ev: PageTransitionEvent) => {
    // Back-forward cache restores the old React tree without remounting —
    // clear a zombie "running" flag so the UI can rejoin the checkpoint.
    if (ev.persisted) {
      abortRef.current?.abort();
      runningRef.current = false;
      setRunning(false);
      stopStream();
      abortRef.current = null;
    }
    pull();
  };
  window.addEventListener("focus", onFocus);
  document.addEventListener("visibilitychange", onVisible);
  window.addEventListener("pageshow", onPageShow);

  const id = window.setInterval(() => {
    // Stay armed across later turns. Idle and terminal sessions make no requests.
    const snap = snapshotRef.current;
    // A rejected first turn may create a session without ever emitting an SSE snapshot.
    if (!snap ? missingReads < 2 : !isChatStreamBoundary(snap.status)) pull();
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
