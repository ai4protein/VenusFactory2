import { type MutableRefObject, useMemo, useRef, useState } from "react";
import { LangLink } from "../../components/LangLink";
import type { Lang } from "../../lib/i18n";
import { variantCount } from "../../lib/platformCoverage";
import { kinds, modelPage, orderVariants, plazaLink, type ModelBrowse, type ModelFilter } from "../../lib/supportedModels";
import type { usePlatformCoverage } from "./Coverage";
import { Arrow } from "./Arrow";
import { DirectoryControls } from "./DirectoryControls";
import "./SourceDirectory.css";
import "./SupportedModels.css";

const labels = {
  all: { en: "All", zh: "全部" },
  enabled: { en: "Inference enabled", zh: "已启用推理" },
  pretrained: { en: "Pretrained", zh: "预训练模型" },
  finetuned: { en: "Fine-tuned", zh: "微调模型" },
  foundation: { en: "Backbones", zh: "基础模型" },
  trained: { en: "Trained", zh: "独立训练模型" },
};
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
  const { visible, counts: matches, total, pages, index, start } = modelPage(rows, query, group, view.page);
  const filters: ModelFilter[] = ["all", "enabled", ...kinds.filter(id => counts[id] || group === id)];
  const options = filters.map(id => ({ id, ...labels[id], count: matches[id] }));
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
        <h2 id="lp-model-title">{zh ? "支持的模型" : "Supported Models"}</h2>
        <LangLink className="supported-guide" to="/models?source=platform&kind=model">
          {zh ? "进入模型广场" : "Open Model Plaza"}<Arrow />
        </LangLink>
      </div>
      <DirectoryControls scope="model" lang={lang} description={summary}
        placeholder={zh ? "查找模型或骨干网络" : "Find a model or backbone"}
        filterLabel={zh ? "筛选模型" : "Filter models"} field={field} query={query}
        setQuery={value => update({ ...view, query: value, page: 0 })} group={group}
        choose={id => update({ ...view, group: id, page: 0 })} options={options} />
      <ul className="lp-model-list" id="lp-model-list" ref={list} tabIndex={-1} aria-labelledby="lp-model-title">
        {visible.map((row, i) => {
          const [name, ...suffix] = row.name.split(" · ");
          const type = row.kind === "foundation" ? (zh ? "基础模型" : "Backbone") : labels[row.kind][lang];
          const flag = row.enabled ? (zh ? "已启用推理" : "Inference enabled")
            : (zh ? "未启用直接推理" : "No direct inference");
          return <li key={row.kind + row.name + i}>
            <LangLink to={plazaLink(row)} data-kind={row.kind}>
              <strong>{name}</strong><Arrow />
              <span className="variant-type">{type}{suffix.length > 0 && suffix.join(" · ") !== "Backbone" && " · " + suffix.join(" · ")}</span>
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
        <div className="supported-pages">
          <span role="status" aria-atomic="true">{zh ? `${range}，共 ${total} 个版本` : `${range} of ${total}`}</span>
          {pages > 1 && <>
            <button type="button" disabled={index === 0} onClick={() => turn(index - 1)}
              aria-controls="lp-model-list" aria-label={zh ? "上一页" : "Previous page"}><Arrow /></button>
            <button type="button" disabled={index + 1 >= pages} onClick={() => turn(index + 1)}
              aria-controls="lp-model-list" aria-label={zh ? "下一页" : "Next page"}><Arrow /></button>
          </>}
        </div>
      </div>
      <p className={status === "error" ? "supported-warning" : "source-count"} role="status">
        {status === "error" ? (zh ? "目录暂时无法更新，仍显示上次核对的数据。" : "Refresh failed. Showing the last verified catalog.")
          : status === "done" && summary}
      </p>
    </div>
  </section>;
}
