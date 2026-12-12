import type { ScienceGoal } from "./scienceGoals";
import { isRunActive } from "./runProgress";

/** A resumed run can be in the queue while its checkpoint still says paused. */
export function goalRunStatus(goal?: ScienceGoal): string {
  if (!goal) return "";
  const run = goal.queue;
  if (goal.worker_alive && run && ["paused", "interrupted", "waiting_for_input", "active"].includes(goal.status)) {
    if (run.status === "queued") return "queued";
    if (run.status === "running" && run.cancel_requested) return "stopping";
    if (run.status === "running" && goal.status !== "active") return "running";
  }
  return goal.status;
}

/** One view's reads. A successful action supersedes every earlier poll,
 * including a poll still awaiting a response after pause or resume. */
export function scienceGoalFeed(
  read: () => Promise<{ goals: ScienceGoal[] }>,
  publish: (goals: ScienceGoal[]) => void,
  onError: (error: Error) => void,
  readOnly: boolean,
) {
  let goals: ScienceGoal[] | undefined;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let generation = 0;
  let reading = false;
  let stopped = false;

  function schedule() {
    clearTimeout(timer);
    const running = !goals || goals.some(goal => goal.worker_alive || isRunActive(goal.status));
    if (!stopped && (running || !readOnly)) timer = setTimeout(refresh, running ? 3000 : 15000);
  }

  async function refresh() {
    if (stopped || reading || document.visibilityState === "hidden") return;
    clearTimeout(timer);
    const revision = generation;
    reading = true;
    try {
      const result = await read();
      if (revision === generation) {
        goals = result.goals;
        publish(goals);
      }
    } catch (error) {
      if (revision === generation) onError(error as Error);
    } finally {
      if (revision === generation) {
        reading = false;
        schedule();
      }
    }
  }

  function commit(goal: ScienceGoal) {
    if (stopped) return;
    generation++;
    reading = false;
    const loaded = !!goals;
    goals = [goal, ...(goals || []).filter(previous => previous.id !== goal.id)];
    publish(goals);
    // A first submission can finish before the newly created session's initial GET.
    if (loaded) schedule();
    else void refresh();
  }

  function stop() {
    stopped = true;
    generation++;
    clearTimeout(timer);
  }

  return { refresh, commit, stop };
}
