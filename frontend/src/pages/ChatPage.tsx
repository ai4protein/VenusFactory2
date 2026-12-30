import { browserUuid } from "../lib/browserUuid";
import { AgentDrafts } from "../lib/agentDrafts";
import { ChatAttachmentUploads } from "../lib/chatAttachmentUploads";
import { conversationHistory } from "./chat/conversationHistory";
import { ConversationCheckpoints } from "./chat/ConversationCheckpoints";
import { checkpointForSession, checkpointPlaceholder } from "./chat/conversationCheckpoint";
import { agentFailureHint, chatMessages, friendlyErrorHint } from "./chat/chatMessages";
import { useChatStream } from "../lib/useChatStream";
import { sanitizeChatSnapshot } from "../lib/chatStreamState";
import { submissionHistoryRow } from "../lib/optimisticHistory";
import { NewChatStart } from "../components/NewChatStart";
import { ChatModeIcon } from "../components/ChatModeIcon";
import { UnifiedChatHistory } from "../components/UnifiedChatHistory";
import { claimNewChatDraft, newChatLocation, CHAT_MODE_LABELS, type ResearchHistoryRow } from "../lib/unifiedChatHistory";
import { manualQuestion } from "../lib/manualCatalog";
import { moveResearchDraft } from "../lib/researchContinuity";
import { hasAcceptedTurn, matchesSubmittedTurn, type PendingChatTurn } from "../lib/pendingChatTurn";
import { useFileTransfer } from "../lib/useFileTransfer";
import { mergeFiles } from "../lib/fileTransfer";
import { validateUploads } from "../lib/uploadLimits";
import { QuotaNotice } from "../components/QuotaNotice";
import { isDailyQuotaMessage } from "../lib/onlineQuota";
import { SidebarContent, useSidebar } from "../components/AppSidebar";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Navigate, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { chatSessionLocation, chatRouteKey } from "../lib/chatSessionRoute";
import { ResearcherPanel, type ResearcherPanelHandle } from "../components/ResearcherPanel";
import { ResearchNotebook } from "../components/ResearchNotebook";
import "../researcher.css";
import "../chat-layout.css";
import { ChatNotice, useDismissibleError } from "../components/ChatNotice";
import { AgentExecutionPicker } from "../components/AgentExecutionPicker";
import { ContextUsageRing } from "../components/ContextUsageRing";
import { isRunActive } from "../lib/runProgress";
import { activeSessionStorageKey, sessionsForMode, sessionCandidates, abbreviateSessionTitle } from "../lib/chatSessions";
import { useChatSessionHistory } from "../lib/useChatSessionHistory";
import { SessionPreviewCache } from "../lib/sessionPreviewCache";
import { PageLoading } from "../components/PageLoading";
import { ScienceGoalPanel } from "../components/ScienceGoalPanel";
import { ChatSuggestions, ChatTimeline } from "../components/ChatTimeline";
import { ConversationFiles } from "./chat/ConversationFiles";
import { AgentInput, AgentSubmit } from "./chat/AgentComposerControls";
import { isResearchNoiseTool, type ToolExecution } from "../components/ToolExecutionCard";
import {
  cancelChatSession,
  createChatSession,
  deleteChatSession,
  getChatSession,
  invalidateChatSessionRead,
  getChatSessionAuthHeaders,
  iterationDecide,
  type ChatSnapshot,
  uploadFiles
} from "../lib/api";
import { streamSSEFromPost, streamSSEFromGet } from "../lib/sse";
import { runChatStreamAction, runChatUpdateAction, cancelChatStreamAction } from "../lib/chatActions";
import { AttachedFiles, ComposerFilePicker, type AttachmentPanel } from "./chat/ComposerAttachments";
import { type WorkspaceFile } from "../lib/workspaceApi";
import { persistChatMode, type ChatMode } from "../lib/useModelRegistry";
import { useChatTimeline } from "./chat/useChatTimeline";
import { readFailure, submissionHint } from "../lib/responseError";
import { SessionReadError } from "./chat/SessionReadError";
import { useChatRecovery } from "./chat/useChatRecovery";
import { useChatQuota } from "./chat/useChatQuota";
import { useChatModels } from "./chat/useChatModels";
import { LocalChatModelPicker } from "./chat/LocalChatModelPicker";
import { useLang } from "../lib/i18n";
import { useDocumentMeta } from "../lib/useDocumentMeta";

type ChatPageProps = {
  runtimeMode: "unknown" | "local" | "online";
};

export function ChatPage({ runtimeMode }: ChatPageProps) {
  const { lang } = useLang();
  const [params] = useSearchParams();
  const { sessionId } = useParams();
  if (!sessionId && params.get("mode") === "scientist") {
    if (runtimeMode === "unknown") return <PageLoading/>;
    if (runtimeMode === "online") {
      const target = newChatLocation(lang, "science_agent", params.get("new") || browserUuid());
      return <Navigate replace to={params.get("entry") === "home" ? target + "&topic=scientist" : target} />;
    }
  }
  return <ChatWorkspace workspaceEnabled={runtimeMode === "local"} />;
}

function ChatWorkspace({ workspaceEnabled }: { workspaceEnabled: boolean }) {
  const { lang, t: translate } = useLang();
  const t = translate(chatMessages);
  useDocumentMeta({ title: t.docTitle, description: t.docDescription });
  const { sessionId: routeSessionId = "" } = useParams();
  const navigate = useNavigate();
  const handledRoute = useRef<string | null>(null);
  const routeInitialized = useRef(false);
  const [sessionId, setSessionId] = useState<string>("");
  const [failedRead, setFailedRead] = useState<{ id: string; reason: ReturnType<typeof readFailure> } | null>(null);
  const sessionLoad = useRef({ target: "", revision: 0, pending: false });
  const sessionPreviews = useRef(new SessionPreviewCache<ChatSnapshot>());
  const sessionCreation = useRef<{ promise: Promise<string>; ownsView: () => boolean } | null>(null);
  useLayoutEffect(() => {
    if (!sessionLoad.current.pending && sessionLoad.current.target !== sessionId) {
      sessionLoad.current = { target: sessionId, revision: sessionLoad.current.revision + 1, pending: false };
    }
  }, [sessionId]);
  const { snapshot, streamingIdx, setSnapshot, stopStream, discardStream, updateStream } = useChatStream();
  const [message, setMessage] = useState("");
  // Only a draft restored after an interrupted POST may be reconciled later.
  const unconfirmedTurn = useRef<{
    pending: PendingChatTurn; files: File[]; workspaceFiles: WorkspaceFile[];
  } | null>(null);
  const [files, setFiles] = useState<File[]>([]);
  const [attachmentUploads] = useState(() => new ChatAttachmentUploads());
  const [composerElement, setComposerElement] = useState<HTMLDivElement | null>(null);
  const [addingFiles, setAddingFiles] = useState(false);
  const addingFilesRef = useRef(false);
  const [workspaceFiles, setWorkspaceFiles] = useState<WorkspaceFile[]>([]);
  const [scientistRunning, setGoalRunning] = useState(false);
  const [scientistSessionId, setScientistSessionId] = useState("");
  const [scientistDraftRevision, setScientistDraftRevision] = useState(0);
  const [goalStatuses, setGoalStatuses] = useState<Record<string, string>>({});
  const [error, setError, dismissError] = useDismissibleError();
  const [noticeTarget, setNoticeTarget] = useState<HTMLDivElement | null>(null);
  const [workspaceParams] = useSearchParams();
  const researcherMode = workspaceParams.get('mode') === 'researcher';
  const visibleModeRef = useRef(workspaceParams.get('mode'));
  visibleModeRef.current = workspaceParams.get('mode');
  const [chatMode, setChatMode] = useState<ChatMode>(() => workspaceParams.get("mode") === "scientist" ? "science_expert" : "science_agent");
  const activeModeRef = useRef(chatMode);
  const { sessions, setSessions, historyActivity, onHistoryActivity, activeSessionTitle, fetchSessions } =
    useChatSessionHistory(sessionId, snapshot, chatMode);
  const researcherPanelRef = useRef<ResearcherPanelHandle>(null);
  const [researchReports, setResearchReports] = useState<ResearchHistoryRow[]>([]);
  const goalRunning = chatMode === "science_expert" && scientistRunning;
  const [researchToolbar, setResearchToolbar] = useState<HTMLDivElement | null>(null);
  const [scienceComposer, setScienceComposer] = useState<HTMLDivElement | null>(null);
  const [scienceActions, setScienceActions] = useState<HTMLDivElement | null>(null);
  const [scienceFooter, setScienceFooter] = useState<HTMLDivElement | null>(null);
  const { chatQuota, refreshChatQuota, quotaPill, sendTooltip } = useChatQuota(lang, t);
  const isLocalMode = chatQuota?.mode === "local";
  const [modelSwitchNotice, setModelSwitchNotice] = useState("");
  const {
    agentExecution, setAgentExecution, setAgentPicker, agentBlockedReason,
    getModelRequest, restoreSessionModel, showLocalModelControls, localPicker,
  } = useChatModels({ chatMode, isLocalMode, lang, t });
  const [startingTurn, setStartingTurn] = useState(false);

  function detachStream() {
    sessionPreviews.current.remember(snapshotRef.current);
    const controller = abortRef.current;
    abortRef.current = null;
    controller?.abort();
    runningRef.current = false;
    discardStream();
    setPendingTurn(null);
    setRunning(false); setStartingTurn(false); stopStream();
  }

  const [filePicker, setFilePicker] = useState<AttachmentPanel>(null);
  const [agentDrafts] = useState(() => new AgentDrafts());
  const draftInProgress = useRef(false);
  useLayoutEffect(() => {
    if (chatMode === "science_agent") draftInProgress.current = Boolean(message || files.length || workspaceFiles.length);
    const owner = chatMode === "science_agent" ? sessionId : "";
    const restored = agentDrafts.sync(owner, { message, files, workspaceFiles });
    if (!restored) return;
    setMessage(restored.message);
    setFiles(restored.files);
    setWorkspaceFiles(restored.workspaceFiles);
    setFilePicker(null);
  }, [agentDrafts, sessionId, chatMode, message, files, workspaceFiles]);

  const LEGACY_SESSION_STORAGE_KEY = "vf2_active_session_id";
  const modeChoiceRevision = useRef(0);
  const { closeOnNarrow } = useSidebar();

  const freshDraftId = workspaceParams.get("new") || "";
  const routeMode = researcherMode ? "researcher" : workspaceParams.get("mode") === "scientist" ? "science_expert" : "science_agent";
  useEffect(() => {
    const helpQuestion = !routeSessionId && routeMode === "science_agent" ? manualQuestion(workspaceParams.get("help"), lang) : "";
    const key = chatRouteKey(routeSessionId, routeMode) + (helpQuestion ? ":help:" + workspaceParams.get("help") : "") + (!routeSessionId && freshDraftId ? ":new:" + freshDraftId : "");
    if (handledRoute.current === key) return;
    const initial = !routeInitialized.current;
    routeInitialized.current = true;
    handledRoute.current = key;
    if (runningRef.current && (routeSessionId !== sessionLoad.current.target || routeMode !== activeModeRef.current)) {
      detachStream();
    }
    if (routeMode === "researcher") {
      // Researcher has its own selection. Invalidate pending chat reads even
      // for a new report, without cancelling a background run.
      sessionLoad.current = { target: sessionId, revision: sessionLoad.current.revision + 1, pending: false };
      void Promise.all([refreshChatQuota(), fetchSessions()]).catch(() => {});
      return;
    }
    if (freshDraftId && !routeSessionId) {
      if (routeMode !== activeModeRef.current) handleChatModeChange(routeMode, "", false);
      createAndActivateSession(false, claimNewChatDraft(routeMode, freshDraftId, sessionStorage));
      void Promise.all([refreshChatQuota(), fetchSessions()]).catch(() => {});
      return;
    }
    if (helpQuestion) {
      if (activeModeRef.current !== 'science_agent') handleChatModeChange('science_agent', undefined, false);
      createAndActivateSession(false);
      setMessage(helpQuestion);
      void Promise.all([refreshChatQuota(), fetchSessions()]).catch(() => {});
      return;
    }
    // A URL is an explicit selection. Never replace it with a cached or
    // newest conversation when loading fails or the history list is stale.
    if (routeMode !== activeModeRef.current) {
      handleChatModeChange(routeMode, routeSessionId || undefined, false);
    } else if (routeSessionId) {
      void refreshChatQuota();
      void fetchSessions().catch(() => {});
      openSelectedSession(routeSessionId, routeMode);
    } else if (initial) {
      void bootstrapSession();
    } else {
      createAndActivateSession(false);
    }
  }, [routeSessionId, routeMode, workspaceParams.get('help'), freshDraftId]);

  const readFailureReason = !researcherMode && chatMode === "science_agent" && !snapshot &&
    failedRead?.id === sessionId ? failedRead.reason : null;
  const { running, setRunning, abortRef, runningRef, snapshotRef, viewMounted } = useChatRecovery({
    sessionId: readFailureReason ? "" : sessionId, chatMode, researcherMode, snapshot, stopStream, refreshCurrentSession,
  });
  const agentWorking = !researcherMode && chatMode === "science_agent" && (running || isRunActive(snapshot?.status));
  const { pendingTurn, setPendingTurn, visibleHistory, chatLayoutRef, timelineRef, rememberScroll } =
    useChatTimeline({ sessionId, chatMode, researcherMode, snapshot });

  function syncSessionUrl(sid: string, mode: ChatMode | "researcher", replace = false) {
    handledRoute.current = chatRouteKey(sid, mode);
    navigate(chatSessionLocation(lang, sid, mode, workspaceParams), { replace });
  }

  function rememberActiveSession(mode: ChatMode, sid: string) {
    try { sessionStorage.setItem(activeSessionStorageKey(mode), sid); } catch { /* URL restores the session. */ }
    if (mode === "science_expert") setScientistSessionId(sid);
  }

  async function ensureGoalSession() {
    if (sessionId) return sessionId;
    const pending = sessionCreation.current;
    if (pending?.ownsView()) return pending.promise;
    const ownsView = currentSessionView();
    const promise = createChatSession("science_expert").then(created => {
      // The original submission still owns its ID after navigation, but
      // only the initiating draft may claim the URL or move its attachments.
      if (ownsView()) {
        moveResearchDraft("scientist:draft", "scientist:" + created.session_id);
        rememberActiveSession("science_expert", created.session_id);
        setSessionId(created.session_id);
        syncSessionUrl(created.session_id, "science_expert", true);
      }
      return created.session_id;
    });
    sessionCreation.current = { promise, ownsView };
    try { return await promise; }
    finally { if (sessionCreation.current?.promise === promise) sessionCreation.current = null; }
  }

  function createAndActivateSession(updateUrl = true, resetDraft = true) {
    if (startingTurn) return;
    detachStream();
    if (updateUrl) syncSessionUrl("", activeModeRef.current);
    // A new conversation starts as a local draft, not a persisted empty row.
    sessionLoad.current = { target: "", revision: sessionLoad.current.revision + 1, pending: false };
    rememberActiveSession(activeModeRef.current, "");
    setSessionId("");
    setSnapshot(null);
    snapshotRef.current = null;
    if (activeModeRef.current === "science_agent") {
      if (resetDraft) {
        agentDrafts.adopt("");
        setMessage(""); setFiles([]); setWorkspaceFiles([]);
      }
    } else if (resetDraft) {
      setScientistDraftRevision(value => value + 1);
    }
    setError("");
    stopStream();
    setModelSwitchNotice("");
    closeOnNarrow();
  }

  async function deleteAndSelectNextSession(targetId: string) {
    const deletingActive = !researcherMode && targetId === sessionId;
    const ownsSelection = currentSessionView(targetId);
    if (running && deletingActive) return false;
    setError("");
    try {
      await deleteChatSession(targetId);
      sessionPreviews.current.forget(targetId);
      agentDrafts.forget(targetId);
      setSessions(previous => previous.filter(row => row.session_id !== targetId));
      const list = await fetchSessions().catch(() => sessions);
      // A delayed delete may update history, but cannot navigate a different view.
      if (!deletingActive || !ownsSelection()) return true;
      const next = sessionsForMode(list, activeModeRef.current).find(row => row.session_id !== targetId);
      if (next) {
        const opening = refreshCurrentSession(next.session_id);
        const ownsNext = currentSessionView(next.session_id);
        try { await opening; }
        catch (err) {
          if (ownsNext()) {
            createAndActivateSession(true, false);
            setError(err instanceof Error ? err.message : t.errHintSession);
          }
        }
      } else createAndActivateSession(true, false);
      return true;
    } catch (err) {
      if (!deletingActive || ownsSelection()) setError(err instanceof Error ? err.message : t.errDeleteSession);
      return false;
    }
  }

  async function bootstrapSession() {
    let bootstrapRevision = sessionLoad.current.revision;
    setError("");
    const quotaRequest = refreshChatQuota();
    const sessionsRequest = fetchSessions().catch(() => sessions);
    const [quota, list] = await Promise.all([quotaRequest, sessionsRequest]);
    // A late initial read must not replace an explicit selection or the
    // first turn while its session ID is still being allocated.
    const stillIdle = () => viewMounted.current && visibleModeRef.current !== "researcher" &&
      sessionLoad.current.revision === bootstrapRevision && !runningRef.current &&
      !draftInProgress.current && !addingFilesRef.current && !sessionCreation.current;
    if (!stillIdle()) return;
    const mode = activeModeRef.current;
    const remembered = sessionStorage.getItem(activeSessionStorageKey(mode));
    if (remembered === "") return;
    const candidates = sessionCandidates(list, mode, remembered, sessionStorage.getItem(LEGACY_SESSION_STORAGE_KEY));

    for (const sid of candidates) {
      if (!stillIdle()) return;
      if (!list.find((s) => s.session_id === sid)) continue;
      try {
        await refreshCurrentSession(sid, { localMode: quota?.mode === "local", syncComposer: modeChoiceRevision.current === 0 });
        return;
      } catch {
        if (sessionLoad.current.target !== sid) return;
        bootstrapRevision = sessionLoad.current.revision;
        // inaccessible session — already cleaned up by refreshCurrentSession, try next
      }
    }

    if (stillIdle()) createAndActivateSession(false, false);
  }

  function openSelectedSession(id: string, mode: ChatMode) {
    if (sessionLoad.current.target === id && sessionLoad.current.pending) return;
    void refreshCurrentSession(id, { syncComposer: true, mode, updateUrl: false }).catch(err => {
      // Agent shows an actionable state in the timeline, including on direct links.
      if (mode !== "science_agent") setError(err instanceof Error ? err.message : t.errHintSession);
    });
  }

  async function refreshCurrentSession(
    targetId?: string,
    opts?: { localMode?: boolean; syncComposer?: boolean; mode?: ChatMode; updateUrl?: boolean; finishedRun?: string; checkReceipt?: boolean }
  ) {
    const sid = targetId || sessionId;
    const requestedMode = opts?.mode ?? activeModeRef.current;
    if (!sid) return;
    // Soft-rejoin / focus polls pass the same session id — only sync the
    // composer mode when opening a different session (or first bootstrap).
    const switchingSession = !sessionId || Boolean(targetId && targetId !== sessionId);
    const syncComposer = opts?.syncComposer ?? switchingSession;
    const requestedModeRevision = modeChoiceRevision.current;
    const navigation = syncComposer || !sessionLoad.current.target;
    if (navigation) {
      setFailedRead(null);
      if (sid !== sessionLoad.current.target) detachStream();
      sessionLoad.current = { target: sid, revision: sessionLoad.current.revision + 1, pending: true };
      setSessionId(sid);
      const cached = sessionPreviews.current.peek(sid);
      const preview = cached && (cached.chat_mode === "science_expert" ? "science_expert" : "science_agent") === requestedMode ? cached : null;
      setSnapshot(preview);
      snapshotRef.current = preview;
      if (opts?.updateUrl !== false) syncSessionUrl(sid, requestedMode);
    } else if (sessionLoad.current.pending || sessionLoad.current.target !== sid) return;
    const isCurrentRequest = currentSessionView(sid);
    const reader = abortRef.current;
    const mayApply = () => isCurrentRequest() && (navigation || reader === abortRef.current);
    try {
      const saved = await getChatSession(sid).catch(error => {
        if (!opts?.checkReceipt || !mayApply() || readFailure(error) !== "unavailable") throw error;
        // One bounded read retry when the failure also affected the first GET.
        invalidateChatSessionRead(sid);
        return getChatSession(sid);
      });
      const s = sanitizeChatSnapshot(saved);
      if (!mayApply()) return;
      sessionPreviews.current.remember(s);
      const savedMode = s.chat_mode === "science_expert" ? "science_expert" : "science_agent";
      if (syncComposer && savedMode !== requestedMode) {
        sessionLoad.current.pending = false;
        handleChatModeChange(savedMode, sid);
        return;
      }
      setSnapshot(s);
      snapshotRef.current = s;
      const restored = unconfirmedTurn.current;
      if (restored?.pending.sessionId === sid && matchesSubmittedTurn(s.history, restored.pending)) {
        unconfirmedTurn.current = null;
        setMessage(current => current === restored.pending.text ? "" : current);
        setFiles(current => current === restored.files ? [] : current);
        setWorkspaceFiles(current => current === restored.workspaceFiles ? [] : current);
        restored.files.forEach(file => attachmentUploads.forget(file, sid));
      }
      stopStream();
      setSessionId(sid);
      if (syncComposer) setModelSwitchNotice("");
      rememberActiveSession(requestedMode, sid);
      if (requestedMode === "science_agent" && s.active_run?.kind === "agent" &&
          s.active_run.id !== opts?.finishedRun && isRunActive(s.active_run.status) && !abortRef.current) {
        void reconnectRun(s, isCurrentRequest);
      }
      if (!syncComposer || requestedModeRevision !== modeChoiceRevision.current) return;
      if (requestedMode === "science_agent") restoreSessionModel(s, opts?.localMode);
    } catch (err) {
      if (!mayApply()) return;
      const msg = err instanceof Error ? err.message : "";
      // A preview cannot stand in for a failed authenticated refresh.
      // A transient background poll must not blank the already loaded chat.
      const reason = readFailure(err);
      if (navigation || opts?.checkReceipt || reason !== "unavailable" || /403|404|authentication|forbidden|not found|expired|denied/i.test(msg)) {
        if (requestedMode === "science_agent") setFailedRead({ id: sid, reason });
        sessionPreviews.current.forget(sid);
        setSnapshot(null);
        snapshotRef.current = null;
      }
      if (reason === "missing" || /404|not found/i.test(msg)) {
        if (sid === sessionId && routeSessionId !== sid) {
          setSessionId("");
          setSnapshot(null);
          rememberActiveSession(activeModeRef.current, "");
        }
        if (routeSessionId !== sid) setSessions((prev) => prev.filter((s) => s.session_id !== sid));
      }
      throw err;
    } finally {
      if (isCurrentRequest()) sessionLoad.current.pending = false;
    }
  }

  async function reconnectRun(saved: ChatSnapshot, current: () => boolean) {
    const run = saved.active_run;
    if (!run || abortRef.current || !current()) return;
    const controller = new AbortController();
    abortRef.current = controller; runningRef.current = true; setRunning(true);
    const ownsView = () => abortRef.current === controller && current();
    let completed = false;
    try {
      await streamSSEFromGet(`/api/chat/sessions/${encodeURIComponent(saved.session_id)}/runs/${encodeURIComponent(run.id)}/events`,
        event => { if (ownsView()) handleStreamEvent(event); }, controller.signal,
        getChatSessionAuthHeaders(saved.session_id), saved.event_cursor || "");
      completed = true;
    } catch (error) {
      if (ownsView() && !controller.signal.aborted) setError(error instanceof Error ? error.message : t.errStreamMsg);
    } finally {
      if (ownsView()) {
        abortRef.current = null; runningRef.current = false; setRunning(false); stopStream();
        // A failed reader must yield to the existing timed recovery check.
        // Refreshing the same active run here would immediately start another reader.
        if (completed) {
          await refreshCurrentSession(saved.session_id, { syncComposer: false, finishedRun: run.id }).catch(() => {});
          await fetchSessions().catch(() => {});
        }
      }
    }
  }

  function handleStreamEvent(event: { event: string; data: string }) {
    if (event.event !== "error") {
      const payload = updateStream(event, sessionLoad.current.target);
      if (payload?.execution) setAgentExecution({ harness: payload.execution.harness, model_id: payload.execution.model_id });
      return payload;
    }
    // Interaction ACK failures arrive as SSE frames, not rejected requests.
    if (event.data) {
      try {
        const payload = JSON.parse(event.data) as { message?: string; detail?: string };
        const message = String(payload.message || payload.detail || "").trim();
        if (message) setError(message);
      } catch {
        const message = String(event.data).trim();
        if (message) setError(message);
      }
    }
    stopStream();
  }

  async function addComposerFiles(picked: File[]) {
    if (!picked.length) return;
    if (addingFilesRef.current || running || goalRunning || isWaitingForInteraction) { setError(lang === "zh" ? "请等待当前操作完成后添加文件。" : "Wait for the current operation before attaching files."); return; }
    const ownsView = currentSessionView();
    addingFilesRef.current = true; setAddingFiles(true);
    try {
      await validateUploads(picked);
      if (!ownsView()) return;
      setFiles(previous => mergeFiles(previous, picked));
      setFilePicker(previous => previous === "sources" ? null : previous); setError("");
    } catch (error) { if (ownsView()) setError((error as Error).message); }
    finally { addingFilesRef.current = false; setAddingFiles(false); }
  }

  function beginSessionTurn() {
    if (!sessionId) return;
    // Retire old callbacks and prevent a later refresh from joining their GET.
    sessionLoad.current.revision++;
    invalidateChatSessionRead(sessionId);
  }

  async function sendMessage() {
    if (addingFilesRef.current || runningRef.current) return;
    if (goalRunning || ["science_expert"].includes(chatMode) || agentBlockedReason || isWaitingForInteraction) return;
    if (sessionLoad.current.pending || ((sessionId || routeSessionId) && !snapshot)) return;
    const composedText = message;
    if (agentWorking) return;
    if (!message.trim() && files.length === 0 && workspaceFiles.length === 0) return;
    unconfirmedTurn.current = null;
    const submittedFiles = files;
    const submittedWorkspaceFiles = workspaceFiles;
    let pending: PendingChatTurn = {
      sessionId, text: composedText,
      attachments: [...files.map(file => file.name), ...workspaceFiles.map(file => file.display_name)],
      previousUsers: (snapshot?.history || []).filter(item => item.role === "user"),
    };
    // Paint this turn before creating the session, uploading files or waiting
    // for the first SSE state. Do not insert it into persisted server history.
    beginSessionTurn();
    setPendingTurn(pending);
    runningRef.current = true;
    setError("");
    setRunning(true);
    setMessage("");
    const controller = new AbortController();
    abortRef.current = controller;
    setStartingTurn(true);
    const ownsView = () => abortRef.current === controller;
    let activeSessionId = sessionId;
    let accepted = false;
    let posted = false;
    let submissionError = "";
    const checkSubmission = () => {
      if (!ownsView() || controller.signal.aborted) throw new DOMException("Aborted", "AbortError");
    };
    // Optimistic sidebar title from the first user turn.
    const optimisticTitle = abbreviateSessionTitle(composedText || pending.attachments.join(", ")) || t.newChat;
    const activityKey = browserUuid(), activityDate = Date.now();
    const showActivity = (id: string) => onHistoryActivity(activityKey, submissionHistoryRow("science_agent", activityKey, optimisticTitle, id, activityDate));
    showActivity(sessionId);
    if (optimisticTitle && sessionId) {
      setSessions((prev) =>
        prev.map((item) =>
          item.session_id === sessionId && !(item.title || "").trim()
            ? { ...item, title: optimisticTitle }
            : item
        )
      );
    }

    try {
      if (!activeSessionId) {
        const created = await createChatSession("science_agent");
        activeSessionId = created.session_id;
        checkSubmission();
        pending = { ...pending, sessionId: activeSessionId };
        showActivity(activeSessionId);
        setPendingTurn(pending);
        sessionLoad.current = { target: activeSessionId, revision: sessionLoad.current.revision + 1, pending: false };
        agentDrafts.adopt(activeSessionId);
        setSessionId(activeSessionId);
        rememberActiveSession("science_agent", activeSessionId);
        syncSessionUrl(activeSessionId, "science_agent", true);
        setSessions((prev) => {
          const exists = prev.some((s) => s.session_id === activeSessionId);
          if (exists) {
            return prev.map((item) =>
              item.session_id === activeSessionId && !(item.title || "").trim() && optimisticTitle
                ? { ...item, title: optimisticTitle }
                : item
            );
          }
          return [{
            session_id: activeSessionId,
            created_at: created.created_at,
            model_name: created.model_name,
            history_size: 0,
            status: "",
            title: optimisticTitle || "",
            chat_mode: "science_agent",
          }, ...prev];
        });
      } else if (optimisticTitle) {
        setSessions((prev) =>
          prev.map((item) =>
            item.session_id === activeSessionId && !(item.title || "").trim()
              ? { ...item, title: optimisticTitle }
              : item
          )
        );
      }

      let attachmentPaths = await attachmentUploads.paths(activeSessionId, submittedFiles, uploadFiles);
      if (submittedWorkspaceFiles.length > 0) {
        attachmentPaths = [...attachmentPaths, ...submittedWorkspaceFiles.map((item) => item.storage_path)];
      }
      checkSubmission();

      if (ownsView()) { setFiles([]); setWorkspaceFiles([]); }
      posted = true;
      await streamSSEFromPost(
        `/api/chat/sessions/${encodeURIComponent(activeSessionId)}/messages/stream`,
        {
          text: composedText,
          ...getModelRequest(),
          attachment_paths: attachmentPaths,
          // Pin response language to the UI locale. Backend stores this on
          // session state, so retries and follow-up actions inherit it.
          lang,
        },
        (event) => {
          if (ownsView() && sessionLoad.current.target === activeSessionId) {
            const state = handleStreamEvent(event);
            if (state && hasAcceptedTurn(state.history, pending)) {
              accepted = true;
              setPendingTurn(null);
            }
            setStartingTurn(false);
          }
        },
        controller.signal,
        getChatSessionAuthHeaders(activeSessionId)
      );
      void fetchSessions().catch(() => {});
    } catch (err) {
      if (!ownsView()) return;
      if (!(err instanceof DOMException && err.name === "AbortError")) {
        const text = err instanceof Error ? err.message : t.errStreamMsg;
        submissionError = text.includes("new conversation allowance") || text.includes("quota key is invalid") ? "" : text;
      }
    } finally {
      onHistoryActivity(activityKey, null);
      // Creation, upload, POST and SSE can fail separately. Read the exact
      // session before restoring a draft. A read must never re-submit a turn.
      const here = () => ownsView() && sessionLoad.current.target === activeSessionId;
      const current = () => snapshotRef.current?.session_id === activeSessionId ? snapshotRef.current : null;
      let rejoin: ChatSnapshot | null = null;
      if (here() && activeSessionId && !accepted && !controller.signal.aborted) {
        invalidateChatSessionRead(activeSessionId);
        await refreshCurrentSession(activeSessionId, {
          syncComposer: false, mode: "science_agent", checkReceipt: true,
        }).catch(() => {});
        const saved = current();
        if (here() && saved) {
          const inFlight = saved.active_run?.kind === "agent" && isRunActive(saved.active_run.status);
          accepted = matchesSubmittedTurn(saved.history, pending) || Boolean(inFlight);
          if (inFlight) rejoin = saved;
        }
      }
      if (accepted) {
        submittedFiles.forEach(file => attachmentUploads.forget(file, activeSessionId));
      } else if (!pending.previousUsers.length && activeSessionId && here() && current()?.history.length === 0) {
        setSessions(previous => previous.filter(item => item.session_id !== activeSessionId));
      }
      if (ownsView() && !accepted) {
        if (posted && activeSessionId && !controller.signal.aborted) {
          unconfirmedTurn.current = { pending, files: submittedFiles, workspaceFiles: submittedWorkspaceFiles };
        }
        setMessage(current => current || composedText);
        setFiles(current => current.length ? current : submittedFiles);
        setWorkspaceFiles(current => current.length ? current : submittedWorkspaceFiles);
      }
      if (ownsView() && submissionError && (!accepted || !posted || current()?.status !== "completed" && !rejoin)) {
        setError(submissionError);
      }
      if (ownsView()) {
        runningRef.current = false;
        setPendingTurn(null);
        setRunning(false); setStartingTurn(false);
        stopStream();
        abortRef.current = null;
        if (rejoin) void reconnectRun(rejoin, currentSessionView(activeSessionId));
      }
      await refreshChatQuota();
    }
  }

  function currentSessionView(sid = sessionId) {
    const revision = sessionLoad.current.revision;
    const mode = activeModeRef.current;
    return () => viewMounted.current && sessionLoad.current.target === sid && sessionLoad.current.revision === revision &&
      activeModeRef.current === mode && visibleModeRef.current !== "researcher";
  }

  async function submitSessionAction(url: string, body: unknown, errorMessage: string, refreshOnFailure = false) {
    if (abortRef.current || sessionLoad.current.pending) return false;
    beginSessionTurn();
    const sid = sessionId;
    return runChatStreamAction({
      stream: abortRef,
      current: currentSessionView(sid),
      request: (signal, onEvent) => streamSSEFromPost(url, body, onEvent, signal, getChatSessionAuthHeaders(sid)),
      onStart: () => {
        runningRef.current = true;
        setError(""); setRunning(true); setStartingTurn(true);
      },
      onEvent: event => { setStartingTurn(false); handleStreamEvent(event); },
      onSuccess: () => { void fetchSessions().catch(() => {}); },
      onError: async error => {
        setError(error instanceof Error ? error.message : errorMessage);
        if (refreshOnFailure) await refreshCurrentSession(sid, { syncComposer: false }).catch(() => {});
      },
      onFinish: () => {
        runningRef.current = false;
        setRunning(false); setStartingTurn(false); stopStream();
      },
    });
  }

  async function retryLastMessage() {
    if (!sessionId || agentWorking) return;
    if (!snapshot?.history?.some((h) => h.role === "user")) {
      setError(t.errNoUserMsg);
      return;
    }
    await submitSessionAction(`/api/chat/sessions/${encodeURIComponent(sessionId)}/messages/retry/stream`, {}, t.errRetryMsg);
    await refreshChatQuota();
  }

  async function abortRun() {
    if (!sessionId) return;
    const sid = sessionId;
    const current = currentSessionView(sid);
    await cancelChatStreamAction({
      stream: abortRef, current,
      request: () => cancelChatSession(sid),
      onSuccess: () => {
        setRunning(false);
        // Refresh only the cancelled view, without interrupting a later turn.
        setTimeout(() => {
          if (current() && !abortRef.current) void refreshCurrentSession(sid, { syncComposer: false }).catch(() => {});
        }, 600);
      },
      onError: error => {
        setError(error instanceof Error ? error.message : t.errStopRun);
      },
    });
  }

  async function handleIterationDecision(action: "satisfied" | "modify_plan" | "continue") {
    if (!sessionId || agentWorking || abortRef.current || sessionLoad.current.pending) return;
    beginSessionTurn();
    const sid = sessionId;
    const current = currentSessionView(sid);
    setError("");
    await runChatUpdateAction({
      current: () => current() && !abortRef.current,
      request: () => iterationDecide(sid, action),
      onSuccess: () => refreshCurrentSession(sid, { syncComposer: false }),
      onError: error => setError(error instanceof Error ? error.message : t.errIteration),
    });
  }

  const checkpoint = checkpointForSession(snapshot, chatMode);
  const isWaitingForInteraction = Boolean(snapshot?.pending_interaction || checkpoint);
  useFileTransfer(composerElement, {
    disabled: running || goalRunning || addingFiles || isWaitingForInteraction,
    label: lang === "zh" ? "松开以添加文件" : "Drop files to attach",
    unavailable: lang === "zh" ? "请等待当前操作完成后添加文件。" : "Wait for the current operation before attaching files.",
    unreadable: lang === "zh" ? "请选择文件，暂不支持文件夹。" : "Choose files; folders are not supported.",
    onFiles: addComposerFiles, onError: setError,
  }, !researcherMode && chatMode === "science_agent");
  const composerWaitingText = checkpointPlaceholder(checkpoint, Boolean(snapshot?.pending_interaction), t);

  function handleChatModeChange(next: ChatMode, targetId?: string, updateUrl = true) {
    if (startingTurn || (next === activeModeRef.current && !researcherMode)) return;
    detachStream();
    modeChoiceRevision.current += 1;
    activeModeRef.current = next;
    setChatMode(next);
    persistChatMode(next);
    setFilePicker(null);
    setModelSwitchNotice("");
    setError("");
    stopStream();
    const remembered = sessionStorage.getItem(activeSessionStorageKey(next));
    const nextId = targetId ?? remembered ?? ((next === "science_expert" ? scientistSessionId : "") || sessionCandidates(sessions, next, null, sessionStorage.getItem(LEGACY_SESSION_STORAGE_KEY))[0] || "");
    sessionLoad.current = { target: nextId, revision: sessionLoad.current.revision + 1, pending: false };
    setSessionId(nextId);
    setSnapshot(null);
    snapshotRef.current = null;
    rememberActiveSession(next, nextId);
    if (updateUrl) syncSessionUrl(nextId, next);
    if (nextId) openSelectedSession(nextId, next);
  }

  const pickSuggestion = (text: string) => {
    setMessage(text);
    composerElement?.querySelector<HTMLTextAreaElement>("textarea")?.focus();
  };
  const isNewChat = !routeSessionId && (researcherMode || !sessionId) && !startingTurn && !pendingTurn;
  const history = conversationHistory({
    sessions, reports: researchReports, activity: historyActivity,
    activeMode: researcherMode ? "researcher" : chatMode,
    activeId: researcherMode ? routeSessionId : sessionId, activeTitle: activeSessionTitle,
    agentRunId: agentWorking ? sessionId : "",
    scientistRunId: isRunActive(goalStatuses[scientistSessionId]) ? scientistSessionId : "",
    online: chatQuota?.mode === "online", untitled: t.newChat,
  });

  const agentView = !researcherMode && chatMode === "science_agent";
  // Both local-mode signals and the route must agree before attaching a review to a record.
  const reviewEnabled = workspaceEnabled && isLocalMode && !!routeSessionId &&
    (researcherMode || (routeMode === chatMode && routeSessionId === sessionId));
  const sendDisabled = addingFiles || Boolean((sessionId || routeSessionId) && !snapshot) ||
    goalRunning || Boolean(agentBlockedReason) || isWaitingForInteraction ||
    (!message.trim() && !files.length && !workspaceFiles.length);
  const failedTurn = agentView && sessionId && snapshot?.session_id === sessionId
    && !startingTurn && !pendingTurn && !agentWorking && !isWaitingForInteraction
    && ["error", "failed"].includes(snapshot.status) && snapshot.history.some(item => item.role === "user")
    ? agentFailureHint(snapshot.agent_failure_code, lang === "zh") : undefined;
  const providerPaused = Boolean(failedTurn && snapshot?.agent_failure_code === "upstream_rate_limited");
  const sameFailure = (failedTurn && /model returned no answer/i.test(error))
    || (providerPaused && /model provider returned 429/i.test(error));
  const composerHint = agentBlockedReason || modelSwitchNotice || undefined;
  // Report route IDs are job IDs. Link to an existing chat rather than using a
  // report identifier to read or write a chat notebook.
  const latestChat = researcherMode && routeSessionId && researchReports.some(r => r.id === routeSessionId)
    ? sessions.find(s => workspaceEnabled || s.chat_mode !== "science_expert") : undefined;
  const notebookId = researcherMode ? latestChat?.session_id :
    routeMode === chatMode && routeSessionId === sessionId && snapshot?.session_id === sessionId ? sessionId : "";
  const notebook = notebookId && <ResearchNotebook key={notebookId} sessionId={notebookId} local={workspaceEnabled}
    lang={lang} backToChat={latestChat && chatSessionLocation(lang, latestChat.session_id, latestChat.chat_mode || "science_agent")} />;

  return (
    <div className="chat-page" ref={chatLayoutRef} data-new-chat={isNewChat} data-research-mode={researcherMode ? "researcher" : chatMode}>
      <section className="chat-grid">
        <SidebarContent>
          <UnifiedChatHistory rows={history.rows} activeKey={history.activeKey}
            lang={lang} disabled={startingTurn}
            onOpen={row => {
            if (readFailureReason && row.mode === "science_agent" && row.id === sessionId) {
              openSelectedSession(sessionId, row.mode);
            } else {
              navigate(chatSessionLocation(lang, row.id, row.mode));
            }
            closeOnNarrow();
          }}
            onDelete={row => row.mode === "researcher" ? researcherPanelRef.current?.deleteReport(row.id) || Promise.resolve(false) : deleteAndSelectNextSession(row.id)}/>
        </SidebarContent>

        <section className="chat-panel center quota-notice-anchor">
          <div className="timeline-column">
            <div className="chat-notice-stack" ref={setNoticeTarget}>
              <QuotaNotice quota={chatQuota} lang={lang} />
              {error && !isDailyQuotaMessage(error) && !sameFailure && <ChatNotice lang={lang} message={/exceeds 10 MB|超过 10 MB|Each file must be 10 MB|turn limit|轮上限|message is too long|消息太长/i.test(error) ? error : friendlyErrorHint(error, t)} onDismiss={dismissError} />}
            </div>
            <div className="timeline-wrap" ref={timelineRef} onScroll={rememberScroll}>
            {isNewChat && <NewChatStart scientistIntro={!workspaceEnabled && routeMode === "science_agent" && workspaceParams.get("topic") === "scientist"} scientistAvailable={workspaceEnabled} mode={routeMode} lang={lang} onChange={next => navigate(newChatLocation(lang, next, freshDraftId || browserUuid()), { replace: true })}/>}
            <ResearcherPanel reviewEnabled={reviewEnabled && researcherMode} onHistoryActivity={onHistoryActivity} ref={researcherPanelRef} freshDraftId={freshDraftId} onHistoryChange={setResearchReports} routeJobId={researcherMode ? routeSessionId : undefined} onJobChange={(id, replace = false) => { if (visibleModeRef.current === "researcher") syncSessionUrl(id, "researcher", replace); }} noticeTarget={noticeTarget} active={researcherMode} lang={lang} toolbarTarget={researchToolbar} composerTarget={scienceComposer} actionsTarget={scienceActions} footerTarget={scienceFooter} />
            <ScienceGoalPanel onDraftChange={editing => { draftInProgress.current = editing; }} onHistoryActivity={onHistoryActivity} noticeTarget={noticeTarget} readOnly={!workspaceEnabled} toolbarTarget={researchToolbar} composerTarget={scienceComposer} actionsTarget={scienceActions} footerTarget={scienceFooter} sessionId={chatMode === "science_expert" ? sessionId : scientistSessionId} draftRevision={scientistDraftRevision} science={!researcherMode && chatMode === "science_expert"} busy={running}
              reviewEnabled={reviewEnabled && routeMode === "science_expert"}
              ensureSession={ensureGoalSession} onRunning={setGoalRunning}
              onGoalStatus={(sid, status) => setGoalStatuses(previous => previous[sid] === status ? previous : { ...previous, [sid]: status })}
              onChanged={async (sid) => { if (visibleModeRef.current !== "researcher" && activeModeRef.current === "science_expert" && sid === scientistSessionId) void refreshCurrentSession(sid, { syncComposer: false }); await fetchSessions(); }} />
            {readFailureReason && !pendingTurn && <SessionReadError lang={lang} reason={readFailureReason}
              onRetry={() => openSelectedSession(sessionId, "science_agent")}
              onNewChat={() => navigate(newChatLocation(lang, "science_agent", browserUuid()))} />}
            {agentView && sessionLoad.current.pending && sessionId && !snapshot && !pendingTurn && <PageLoading/>}
            {agentView && (!sessionId || snapshot || pendingTurn) && <ChatTimeline
              reviewEnabled={reviewEnabled && snapshot?.session_id === sessionId && snapshot.status === "completed"
                && !startingTurn && !pendingTurn && !agentWorking && !isWaitingForInteraction}
              running={running}
              items={visibleHistory}
              failedTurn={failedTurn}
              streamingIndex={streamingIdx}
              onSuggestedPrompt={isNewChat ? undefined : pickSuggestion}
              sessionId={sessionId}
              toolExecutions={(snapshot?.tool_executions || []).filter(
                (e) => !isResearchNoiseTool(e as ToolExecution)
              )}
              securityEvents={!researcherMode && snapshot?.security_events || []}
              onRetry={() => void retryLastMessage()}
              retryDisabled={running || startingTurn || goalRunning || Boolean(agentBlockedReason)}
              onQuoteReply={(text) => {
                const lines = text.split("\n").slice(0, 3);
                const quoted = lines.map((l) => `> ${l}`).join("\n");
                setMessage((prev) => `${quoted}\n\n${prev}`);
              }}
            />}
            {!researcherMode && snapshot && (
              <ConversationCheckpoints
                checkpoint={checkpoint} snapshot={snapshot} sessionId={sessionId} agentView={chatMode === "science_agent"}
                agentWorking={agentWorking} streaming={streamingIdx >= 0} running={running} t={t}
                submitSessionAction={submitSessionAction} onNotice={setModelSwitchNotice}
                handleIterationDecision={handleIterationDecision}
              />
            )}
            </div>
          </div>
          {!readFailureReason && (researcherMode || chatMode === "science_agent" || workspaceEnabled) && <div className="composer" ref={setComposerElement} data-science={!researcherMode && chatMode === "science_expert"}>
            <div className="scientist-composer-input" ref={setScienceComposer} />
            {agentView && (
              <AgentInput value={message} onChange={value => {
                unconfirmedTurn.current = null;
                setMessage(value);
              }} onSend={sendMessage}
                disabled={agentWorking || goalRunning || isWaitingForInteraction}
                placeholder={isWaitingForInteraction ? composerWaitingText : t.composerPlaceholder} />
            )}
            <div className={`composer-row${showLocalModelControls ? " composer-row--expert" : ""}`}>
              <div className={`composer-controls${agentView ? " composer-controls--agent" : ""}`}>
                {!isNewChat && <span className="research-workspace-header chat-current-mode" aria-label={lang === "zh" ? "当前模式" : "Current mode"}>
                  <ChatModeIcon mode={researcherMode ? "researcher" : chatMode}/><span>{CHAT_MODE_LABELS[researcherMode ? "researcher" : chatMode]}</span>
                </span>}
                <div className="research-execution-controls" ref={setResearchToolbar}>
                  <div className="agent-execution-controls" hidden={researcherMode || chatMode !== "science_agent"}>
                    <AgentExecutionPicker
                      online={!isLocalMode} value={agentExecution}
                      rateLimited={providerPaused || error === submissionHint("provider")}
                      onChange={(next, userInitiated = true) => {
                        if (userInitiated) modeChoiceRevision.current += 1;
                        setAgentExecution(next);
                      }}
                      lang={lang} onStatusChange={setAgentPicker}
                      onNewChat={() => navigate(newChatLocation(lang, "science_agent", browserUuid()))}
                      locked={Boolean(snapshot?.execution) || Boolean(snapshot?.history?.some(h => h.role === "user"))}
                      busy={running || goalRunning || Boolean(sessionId && !snapshot)}
                    />
                  </div>
                  {!researcherMode && showLocalModelControls && (
                    <LocalChatModelPicker {...localPicker} t={t} onSwitch={() => {
                      if (snapshot?.history?.length) setModelSwitchNotice(t.noticeModelSwitched);
                    }} />
                  )}
                </div>
              </div>
              <div className="composer-actions">
                <div className="scientist-composer-actions" ref={setScienceActions} />
                {agentView && <>
                  <ContextUsageRing context={snapshot?.agent_context} nativeContext={snapshot?.kimi_context} lang={lang} />
                  <ComposerFilePicker panel={filePicker} onChange={setFilePicker} running={running} t={t}
                    workspaceEnabled={workspaceEnabled} addComposerFiles={addComposerFiles}
                    onWorkspaceFiles={picked => setWorkspaceFiles(previous => [...previous, ...picked.filter(file => !previous.some(old => old.id === file.id))])} />
                  <AgentSubmit agentWorking={agentWorking} disabled={sendDisabled} sendTooltip={sendTooltip}
                    t={t} onSend={sendMessage} onStop={abortRun} />
                </>}
              </div>
            </div>
            <div className="composer-guidance">
              {agentView && (
                <span className="composer-help" role={composerHint ? "status" : undefined} title={composerHint}>
                  {composerHint || (lang === "zh" ? "Enter 发送 · Shift + Enter 换行" : "Enter to send · Shift + Enter for a new line")}
                </span>
              )}
              <div className="scientist-composer-footer" ref={setScienceFooter}/>
            </div>
            {agentView && (files.length > 0 || workspaceFiles.length > 0) && (
              <AttachedFiles files={files} workspaceFiles={workspaceFiles} running={running} lang={lang}
                workspaceSuffix={t.workspaceSuffix} onRemoveFile={index => {
                  attachmentUploads.forget(files[index], sessionId);
                  setFiles(previous => previous.filter((_, i) => i !== index));
                }}
                onRemoveWorkspaceFile={id => setWorkspaceFiles(previous => previous.filter(file => file.id !== id))} />
            )}
          </div>}
          {isNewChat && routeMode === "science_agent" && <ChatSuggestions onPick={pickSuggestion} />}
        </section>

        {(researcherMode || readFailureReason) && <div className="chat-file-actions">{quotaPill}{researcherMode && notebook}</div>}
        {!researcherMode && !readFailureReason && (
          <ConversationFiles sessionId={sessionId} running={running} goalRunning={goalRunning}
            setRunning={setRunning} setError={setError} quota={<>{quotaPill}{notebook}</>} />
        )}
      </section>
    </div>
  );
}
