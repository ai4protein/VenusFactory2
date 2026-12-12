import type { ApprovalDecision } from "../../components/ApprovalCard";
import type { UserResponse } from "../../lib/interactions";
import {
  getAskUserRespondUrl, getApprovalDecideUrl, getClarificationRespondUrl,
  getPlanConfirmUrl, getStepDecideUrl, getSubReportDecideUrl,
  type ClarificationAnswer, type PlanStep,
} from "../../lib/api";
import type { ChatMessages } from "./chatMessages";

export type CheckpointActions = {
  sessionId: string;
  agentWorking: boolean;
  running: boolean;
  t: ChatMessages;
  submitSessionAction: (url: string, body: unknown, error: string, refreshOnFailure?: boolean) => Promise<boolean>;
  onNotice: (notice: string) => void;
};

/** Map each form to its wire format. Stream ownership and navigation stay with the page. */
export function checkpointActions({
  sessionId, agentWorking, running, t, submitSessionAction, onNotice,
}: CheckpointActions) {
  async function submitClarification(answers: ClarificationAnswer[]) {
    if (!sessionId || agentWorking) return;
    await submitSessionAction(getClarificationRespondUrl(sessionId), { answers }, t.errClarification);
  }

  async function submitInteraction(answer: UserResponse) {
    if (!sessionId || agentWorking) return;
    await submitSessionAction(`/api/chat/sessions/${encodeURIComponent(sessionId)}/interactions/respond/stream`, answer, t.errAskUser, true);
  }

  async function submitAskUser(answers: ClarificationAnswer[]) {
    if (!sessionId || agentWorking) return;
    onNotice(t.noticeAskUserSubmitted);
    await submitSessionAction(getAskUserRespondUrl(sessionId), { answers }, t.errAskUser);
  }

  async function submitApproval(decision: ApprovalDecision) {
    if (!sessionId || agentWorking) return;
    onNotice(decision.decision === "approved" ? t.noticeApprovalApproved : t.noticeApprovalRejected);
    await submitSessionAction(getApprovalDecideUrl(sessionId), {
      decision: decision.decision,
      selected_label: decision.selected_label || "",
      feedback: decision.feedback || "",
    }, t.errApproval);
  }

  async function confirmPlan(plan: PlanStep[], autoExecute: boolean) {
    if (!sessionId || agentWorking) return;
    await submitSessionAction(getPlanConfirmUrl(sessionId), { plan, auto_execute: autoExecute }, t.errConfirmPlan);
  }

  async function handleStepDecision(action: "continue" | "abort") {
    if (!sessionId || agentWorking) return;
    await submitSessionAction(getStepDecideUrl(sessionId), { action }, t.errStepDecision);
  }

  async function handleSubReportDecision(action: "continue" | "skip" | "rewrite", comment?: string): Promise<boolean> {
    if (!sessionId || running) return false;
    return submitSessionAction(getSubReportDecideUrl(sessionId), { action, comment: comment || "" }, t.errSubReport);
  }

  return {
    submitInteraction, submitAskUser, submitApproval, submitClarification, confirmPlan,
    handleSubReportDecision, handleStepDecision,
  };
}
