import { type MutableRefObject, useMemo, useRef, useState } from "react";
import { LangLink } from "../../components/LangLink";
import type { Lang } from "../../lib/i18n";
import { variantCount } from "../../lib/platformCoverage";
import { domains, taskLink, tasks, variantPurpose, type TaskKey } from "../../lib/modelTasks";
import { modelPage, orderVariants, plazaLink, type ModelBrowse, type ModelFilter, type Variant } from "../../lib/supportedModels";
import type { usePlatformCoverage } from "./Coverage";
import { Arrow } from "./Arrow";
import { DirectoryControls } from "./DirectoryControls";
import "./SourceDirectory.css";
import "./SupportedModels.css";

const labels: Record<ModelFilter, readonly [string, string]> = {
  all: ["All", "全部"],
  ...domains,
  enabled: ["Inference enabled", "已启用推理"],
};

function TaskCard({ id, rows, lang, enabled }: { id: TaskKey; rows: Variant[]; lang: Lang; enabled: boolean }) {
  const zh = lang === "zh";
  const task = tasks[id];
  const names = [...new Set(rows.map(row =>
    row.name.split(" · ")[0].replace(/^(VenusX|VenusVaccine)_.+$/, "$1")))];
  const ready = rows.filter(row => row.enabled).length;
  const count = zh ? `${rows.length} 个版本` : `${rows.length} ${rows.length === 1 ? "variant" : "variants"}`;
  const availability = zh ? `${ready} 个已启用推理` : `${ready} enabled for inference`;
  // Use up to two family names that fit the compact index.
  const shortest = names.slice().sort((a, b) => a.length - b.length);
  const pair = shortest.slice(0, 2).join(zh ? "、" : ", ");
  const example = pair.length <= 17 ? pair : names[0];
  return <li data-task={id}>
    <LangLink to={taskLink(id, enabled)} data-count={rows.length}>
      <strong>{task.label[zh ? 1 : 0]}</strong><Arrow />
      <span>{task.purpose[zh ? 1 : 0]}</span>
      <span className="task-examples"><b>{count}</b>
        {id !== "foundation" && ready < rows.length ? availability : example}
      </span>
    </LangLink>
  </li>;
}
const initial: ModelBrowse = { group: "all", query: "", page: 0 };

type Props = {
  lang: Lang;
  coverage: ReturnType<typeof usePlatformCoverage>;
  memory: MutableRefObject<ModelBrowse | undefined>;
};

export function SupportedModels({ lang, coverage, memory }: Props) {
  const zh = lang === "zh";
  const { snapshot: { counts, models, current, date }, refresh, status } = coverage;
  const [view, setView] = useState<ModelBrowse>(() => memory.current ?? initial);
  const field = useRef<HTMLInputElement>(null);
  const list = useRef<HTMLUListElement>(null);
  const rows = useMemo(() => orderVariants(models), [models]);
  const { query, group } = view;
  const { visible, buckets, counts: matches, total, pages, index, start } = modelPage(rows, query, group, view.page);
  const detail = Boolean(query.trim()) || group === "foundation";
  const filters = (Object.keys(labels) as ModelFilter[]).filter(id =>
    id !== "other" || group === id || rows.some(row => row.task === "other"));
  const options = filters.map(id => ({ id, en: labels[id][0], zh: labels[id][1], count: matches[id] }));
  const variants = variantCount(counts);
  const summary = zh ? `${variants} 个模型版本，其中 ${counts.enabled} 个已启用推理。`
    : `${variants} model ${variants === 1 ? "variant" : "variants"} · ${counts.enabled} enabled for inference`;

  function update(next: ModelBrowse) {
    memory.current = next;
    setView(next);
  }
  function turn(next: number) {
    update({ ...view, page: next });
    const element = list.current;
    if (!element) return;
    element.focus({ preventScroll: true });
    // Leave the filters in view when the first row already fits. On phones
    // the pager may be several screens below it.
    requestAnimationFrame(() => {
      if (!element.isConnected || document.activeElement !== element) return;
      const top = element.getBoundingClientRect().top;
      const header = document.querySelector(".landing-masthead")?.getBoundingClientRect().bottom ?? 0;
      if (top < header || top + (element.firstElementChild?.clientHeight ?? 0) > window.innerHeight) {
        element.scrollIntoView({ block: "start" });
      }
    });
  }
  const range = total ? `${start + 1}–${start + visible.length}` : "0";
  return <section className="lp-supported" id="supported-models" tabIndex={-1} aria-labelledby="lp-model-title">
    <div className="source-body landing-wrap">
      <div className="source-heading">
        <h2 id="lp-model-title">{zh ? "模型广场" : "Model Plaza"}</h2>
        <LangLink className="supported-guide" to="/models?source=platform&kind=model">
          {zh ? "浏览全部模型" : "Browse all models"}<Arrow />
        </LangLink>
      </div>
      <DirectoryControls scope="model" lang={lang} description={summary}
        placeholder={zh ? "搜索功能或模型名称" : "Find a task or model"}
        filterLabel={zh ? "筛选模型" : "Filter models"} field={field} query={query}
        setQuery={value => update({ ...view, query: value, page: 0 })} group={group}
        choose={id => update({ ...view, group: id, page: 0 })} options={options} />
      <ul className="lp-model-list" id="lp-model-list" data-view={detail ? "variants" : "tasks"}
        data-group={group} ref={list} tabIndex={-1} aria-labelledby="lp-model-title">
        {!detail ? Array.from(buckets, ([id, list]) =>
          <TaskCard key={id} id={id} rows={list} lang={lang} enabled={group === "enabled"} />)
          : visible.map((row, i) => {
          const [name, ...suffix] = row.name.split(" · ");
          const task = tasks[row.task];
          const type = task.label[zh ? 1 : 0];
          const purpose = variantPurpose(row.task, row.name);
          const flag = row.enabled ? (zh ? "已启用推理" : "Inference enabled")
            : (zh ? "未启用直接推理" : "No direct inference");
          return <li key={row.kind + row.name + i}>
            <LangLink to={plazaLink(row)} data-kind={row.kind} data-task={row.task}>
              <strong>{name}</strong><Arrow />
              <span className="variant-type">{type}{suffix.length > 0 && suffix.join(" · ") !== "Backbone" && " · " + suffix.join(" · ")}</span>
              {purpose !== task.purpose && <span>{purpose[zh ? 1 : 0]}</span>}
              <span className="variant-flag" data-enabled={row.enabled}>{flag}</span>
            </LangLink>
          </li>;
        })}
      </ul>
      {!total && <div className="supported-empty">
        <p>{!variants ? (zh ? "当前部署尚未收录模型。" : "No models are listed on this installation.")
          : (zh ? "未找到匹配的模型。" : "No matching models.")}</p>
        {variants > 0 && <button type="button" onClick={() => {
          update(matches.all ? { ...view, group: "all", page: 0 } : initial);
          field.current?.focus();
        }}>{matches.all ? (zh ? "查看其他分类的匹配项" : "Show matches in all categories") :
          (zh ? "显示全部模型" : "Show all models")}</button>}
      </div>}
      <div className="supported-footer">
        <div className="supported-origin">
          <span>{current ? (zh ? "当前部署" : "This installation") : (zh ? "官网目录" : "Hosted catalog")}
            {" · "}<time dateTime={date}>{date}</time></span>
          <button type="button" onClick={refresh} disabled={status === "checking"}>
            {status === "checking" ? (zh ? "核对中…" : "Checking…") : (zh ? "更新目录" : "Refresh catalog")}
          </button>
        </div>
        {detail && <div className="supported-pages">
          <span role="status" aria-atomic="true">{zh ? `${range}，共 ${total} 个版本` : `${range} of ${total}`}</span>
          {pages > 1 && <>
            <button type="button" disabled={index === 0} onClick={() => turn(index - 1)}
              aria-controls="lp-model-list" aria-label={zh ? "上一页" : "Previous page"}><Arrow /></button>
            <button type="button" disabled={index + 1 >= pages} onClick={() => turn(index + 1)}
              aria-controls="lp-model-list" aria-label={zh ? "下一页" : "Next page"}><Arrow /></button>
          </>}
        </div>}
      </div>
      <p className={status === "error" ? "supported-warning" : "source-count"} role="status">
        {status === "error" ? (zh ? "目录暂时无法更新，仍显示上次核对的数据。" : "Refresh failed. Showing the last verified catalog.")
          : status === "done" ? summary : !detail && (zh ? `${total} 个匹配版本` : `${total} matching variants`)}
      </p>
    </div>
  </section>;
}
