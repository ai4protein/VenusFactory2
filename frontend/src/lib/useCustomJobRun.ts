import { useEffect, useMemo, useState } from "react";
import { createCustomJobRun, CustomJobUpdatesInterrupted, type CustomJobPhase, type CustomJobTask } from "./customModelApi";

export function useCustomJobRun(task: CustomJobTask) {
  const [phase, setPhase] = useState<CustomJobPhase>("idle");
  const run = useMemo(() => createCustomJobRun(task, setPhase), [task]);
  useEffect(() => () => run.detach(), [run]);
  return { run, running: phase !== "idle", canCancel: phase === "running", cancelling: phase === "cancelling" };
}

export function jobFailure(error: unknown, lang: string, fallback: string, failedStatus: string) {
  if (error instanceof CustomJobUpdatesInterrupted) {
    return lang === "zh"
      ? { message: "请到“我的作业”查看最新状态。", status: "作业更新已断开" }
      : { message: "Check My jobs for the latest status.", status: "Job updates disconnected" };
  }
  return { message: error instanceof Error ? error.message : fallback, status: failedStatus };
}
