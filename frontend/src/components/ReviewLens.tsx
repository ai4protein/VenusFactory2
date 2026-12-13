import { useMemo, useState, useSyncExternalStore } from "react";
import { BATCH, recommend } from "../lib/reviewLearning";
import type { ReviewContext, ReviewMode, ReviewView } from "../lib/reviewLearning";
import { exportReview, inspect, persistent, snapshot, subscribe, update } from "../lib/reviewJournal";
import type { Action } from "../lib/reviewJournal";
import "./ReviewLens.css";

type Props = ReviewContext & {
  mode: ReviewMode; recordKey: string; zh: boolean;
  onOpen: (view: ReviewView) => void;
};

export function ReviewLens(props: Props) {
  if (!props.recordKey || props.views.length < 2) return null;
  return <Lens key={props.mode + "/" + props.recordKey} {...props}/>;
}

function Lens({ mode, recordKey, phase, repeat, views, zh, onOpen }: Props) {
  const say = (en: string, cn: string) => zh ? cn : en;
  const value = useSyncExternalStore(subscribe, () => snapshot(mode), () => null);
  const current = useMemo(() => {
    try { return inspect(mode, value); } catch { return null; }
  }, [mode, value]);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirmation, setConfirm] = useState<string | null>(null);
  const confirm = confirmation !== null && confirmation === value;
  const [target, setRestore] = useState<{ version: number; snapshot: string | null } | null>(null);
  const restore = target?.snapshot === value ? target.version : null;
  const context = { phase, repeat, views };
  const state = current?.state;
  const enabled = !!current?.data?.enabled;
  const suggested = enabled && state?.version ? recommend(state, context) : null;
  const titles = {
    overview: mode === "scientist" ? say("Plan & results", "计划与结果") :
      mode === "agent" ? say("Answer", "回答") : say("Report", "报告"),
    activity: mode === "researcher" ? say("Sources", "来源") :
      mode === "agent" ? say("Process", "过程") : say("Activity", "过程记录"),
    files: say("Project files", "项目文件"),
  };
  const group = {
    uniform: say("All records", "全部记录"), phase: say("Status", "状态"),
    repeat: say("Iteration", "轮次"), joint: say("Combined", "组合条件"),
    availability: say("File availability", "文件可用性"),
  };
  const reasons = {
    no_candidate: say("No qualifying change", "未通过筛选"), accepted: say("Adopted", "已采用"),
    lost: say("Lost a prior match", "原有命中退步"), tie: say("No gain", "无新增命中"),
  };
  async function save(action: Action) {
    if (busy) return;
    setBusy(true);
    setConfirm(null);
    setRestore(null);
    try {
      const result = await update(mode, value, action);
      setMessage({
        saved: action.type === "vote" ? say("Preference recorded.", "已记录偏好。") : say("Updated.", "已更新。"),
        duplicate: say("Already counted this record.", "此记录已计入，不能重复提交。"),
        stale: say("The history changed. Review the new state first.", "记录已变化，请核对后重试。"),
        full: say("History full. Export before clearing it.", "历史记录已满，清空前请先导出。"),
      }[result]);
    } catch {
      setMessage(say("Could not save. Check browser storage.", "保存失败，请检查浏览器存储。"));
    } finally { setBusy(false); }
  }
  function download() {
    if (!value) return;
    const blob = new Blob([JSON.stringify(exportReview(mode, value), null, 2)], { type: "application/json" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = mode + "-review-history.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  }
  return <div className="vf-review-lens">
    {suggested && <button className="vf-review-jump" type="button" onClick={() => onOpen(suggested)}>
      {say("Suggested view", "推荐查看")} · {titles[suggested]} ↗
    </button>}
    <details className="vf-review-options">
      <summary>{say("Review preferences", "回顾偏好")}{enabled && state ? " · v" + state.version : ""}</summary>
      <div className="vf-review-content">
        {state ? <>
          <p>{persistent()
            ? say("Applies to this mode in this browser, including other people using this profile.", "仅对当前模式生效，共用此浏览器配置的人也能看到偏好。")
            : say("Preferences last until this page reloads.", "偏好仅保留到本页刷新。")}
            {" "}{say("Only explicit votes count. No text or files are saved. Recommendations only change shortcuts.",
              "只统计主动选择，不保存正文或文件。推荐只改变查看入口。")}</p>
          <div className="vf-review-row">
            <button type="button" disabled={busy} onClick={() => save({ type: "enabled", value: !enabled })}>
              {enabled ? say("Pause learning", "暂停学习") : say("Enable learning", "启用学习")}
            </button>
            {state.votes > 0 && <button type="button" onClick={download}>{say("Export history", "导出历史")}</button>}
          </div>
          {enabled && <>
            <strong>{say("Which view should come first for similar records?", "下次遇到类似记录，想优先查看哪一项？")}</strong>
            <div className="vf-review-row">{views.map(view =>
              <button key={view} type="button" disabled={busy}
                onClick={() => save({ type: "vote", context, choice: view, recordKey })}>{titles[view]}</button>)}</div>
            <p>{state.pending}/{BATCH} · {state.frozen ? say("Checking on new records", "新记录验收中") :
              state.pending >= 6 ? say("Comparing rules", "规则复核中") : say("Collecting preferences", "收集偏好中")}
              {" · "}{say("One vote per record. Each round uses six examples, three for selection and three for testing.",
                "每条记录限一票。每轮用 6 票学习、3 票筛选、3 票验收。")}</p>
          </>}
          {!!state.history.length && <div className="vf-review-audit">
            <strong>{say("Recent rounds", "近期轮次")} · {say("Matches on new records", "新记录命中数")}</strong>
            {state.history.slice(-5).reverse().map((item, i) => {
              const rule = item.selected === null ? null : item.trials[item.selected];
              return <div key={state.history.length - i}>
                <span>#{state.history.length - i} · v{item.parent} → v{item.version} · {rule ? group[rule.partition] : "—"}</span>
                <span>{item.future.before}/3 → {item.future.after}/3 · {reasons[item.reason]}</span>
              </div>;
            })}
          </div>}
          {enabled && state.versions.length > 1 && <>
            <div className="vf-review-row">
              <label>{say("Version", "版本")} <select value={restore ?? state.version} onChange={e => setRestore({ version: Number(e.target.value), snapshot: value })}>
                {state.versions.map(v => <option key={v} value={v}>v{v}{v === state.version ? say(" · active", " · 当前") : ""}</option>)}
              </select></label>
              <button type="button" disabled={busy || restore === null || restore === state.version}
                onClick={() => restore !== null && save({ type: "restore", version: restore })}>{say("Restore", "恢复此版")}</button>
            </div>
            {restore !== null && restore !== state.version && state.pending > 0 &&
              <p>{say("Restoring closes the current round. Its votes stay in history.", "恢复将结束未完成的轮次，已有投票保留在历史中。")}</p>}
          </>}
        </> : <p role="alert">{say("Preferences unavailable. Original navigation is unchanged.", "偏好暂不可用，仍可使用原有导航。")}</p>}
        {value && <div className="vf-review-row">{confirm ? <>
          <span>{say("Delete this mode’s local history?", "删除此模式的本地记录？")}</span>
          <button type="button" disabled={busy} onClick={() => save({ type: "clear" })}>{say("Delete", "确认删除")}</button>
          <button type="button" onClick={() => setConfirm(null)}>{say("Cancel", "取消")}</button>
        </> : <button type="button" disabled={busy} onClick={() => setConfirm(value)}>{say("Clear preferences", "清空偏好")}</button>}</div>}
        <span role="status">{message}</span>
      </div>
    </details>
  </div>;
}
