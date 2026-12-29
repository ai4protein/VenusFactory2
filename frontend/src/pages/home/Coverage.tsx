import { type RefObject, useState } from "react";
import { Link } from "react-router-dom";
import { needsPageLoad } from "../../lib/routeRecovery";
import { LangLink } from "../../components/LangLink";
import type { Lang } from "../../lib/i18n";
import { type Coverage, readCoverage, variantCount } from "../../lib/platformCoverage";
import { profileCatalog } from "../../profiles/intro";
import hosted from "../../lib/hostedCatalog.json";
import { inGroup } from "../../lib/sourceDirectory";
import { Arrow } from "./Arrow";

type Snapshot = { counts: Coverage; date: string; current?: boolean };

// Remember only the latest successful aggregate in this tab, never the
// raw page, session identity or responses from personal workspaces.
let verified: Snapshot | undefined;

export function usePlatformCoverage() {
  const [snapshot, setSnapshot] = useState<Snapshot>(() => verified ?? hosted);
  const [status, setStatus] = useState<"idle" | "checking" | "error" | "done">("idle");
  // Opening the catalog starts a browser workspace. Keep the landing page
  // stateless until the visitor explicitly checks the current deployment.
  async function refresh() {
    if (status === "checking") return;
    setStatus("checking");
    const controller = new AbortController();
    const deadline = window.setTimeout(() => controller.abort(), 20000);
    try {
      const { platform } = await import("../../lib/modelPlatform");
      const counts = await readCoverage(path => platform(path, { signal: controller.signal }));
      verified = { counts, current: true, date: new Date().toISOString().slice(0, 10) };
      setSnapshot(verified);
      setStatus("done");
    } catch {
      setStatus("error");
    } finally {
      window.clearTimeout(deadline);
    }
  }
  return { snapshot, status, refresh };
}

type Props = { lang: Lang; coverage: ReturnType<typeof usePlatformCoverage> };

type StripProps = Props & {
  button: RefObject<HTMLButtonElement>;
  expanded: boolean;
  setExpanded: (open: boolean) => void;
  showSearch: () => void;
};

export function CoverageStrip({ lang, coverage, expanded, setExpanded, showSearch, button }: StripProps) {
  const zh = lang === "zh";
  const { counts, date, current } = coverage.snapshot;
  const metrics = [
    { id: "variants", n: variantCount(counts), text: zh ? "服务端模型版本" : "Server model variants", dest: `/${lang}/models?source=platform&kind=model` },
    { id: "profiles", n: profileCatalog.count, text: zh ? "Pfam 家族模型" : "Pfam profiles", dest: `/${lang}${profileCatalog.route}` },
    { id: "data", n: inGroup("data").length, text: zh ? "数据库与数据服务" : "Data resources", dest: "#databases" },
    { id: "literature", n: inGroup("literature").length, text: zh ? "文献来源" : "Literature sources", dest: "#literature" },
  ];
  const origin = current ? (zh ? "当前部署" : "This installation") : (zh ? "官网目录" : "Hosted catalog");
  return <section className="lp-coverage landing-wrap" id="catalog" tabIndex={-1} aria-label={zh ? "平台概览" : "Platform overview"}>
    <button type="button" ref={button} className="lp-toggle" aria-expanded={expanded} aria-controls="resource-panel"
      onClick={() => setExpanded(!expanded)}>
      <strong>{zh ? "资源目录" : "Resource directory"}
        <svg width="16" height="16" viewBox="0 0 16 16" stroke="currentColor" strokeWidth="1.5" fill="none" aria-hidden="true">
          <path d="M2 8h12"/>{!expanded && <path d="M8 2v12"/>}
        </svg>
      </strong>
      <time dateTime={date} title={origin}>{date}</time>
    </button>
    {metrics.map(m => <Link to={m.dest} reloadDocument={needsPageLoad(m.dest)} key={m.id} className="lp-metric" data-metric={m.id}
      onClick={m.dest.startsWith("#") ? () => setExpanded(true) : undefined}>
      <strong>{m.n}</strong><span>{m.text}</span>
    </Link>)}
    <button type="button" className="lp-find" onClick={showSearch} aria-controls="resource-panel">
      <svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7">
        <circle cx="10.5" cy="10.5" r="7.5"/><path d="m16 16 5 5"/>
      </svg>
      {zh ? "检索模型" : "Search models"}
    </button>
  </section>;
}

export function CatalogStatus({ lang, coverage }: Props) {
  const zh = lang === "zh";
  const { snapshot: { counts, current }, status, refresh } = coverage;
  return <div className="lp-catalog-status">
    <div className="lp-class-counts">
      <LangLink data-metric="enabled" to="/models?source=platform&kind=inference">
        <strong>{counts.enabled}</strong> {zh ? "已启用推理" : "Inference enabled"}<Arrow />
      </LangLink>
      <LangLink data-metric="tools" to="/models?source=platform&kind=tool">
        <strong>{counts.tools}</strong> {zh ? "分析与检索工具" : "Tools"}<Arrow />
      </LangLink>
    </div>
    <div className="lp-metric-origin">
      <span>{current ? (zh ? "当前部署" : "This installation") : (zh ? "官网目录" : "Hosted catalog")}</span>
      <button type="button" onClick={refresh} disabled={status === "checking"}>
        <svg width="15" height="15" fill="none" stroke="currentColor" strokeWidth="1.65" viewBox="0 0 20 20" aria-hidden="true">
          <path d="M17 9A7 7 0 1 0 15.8 14M17 3v6h-6"/>
        </svg>
        {status === "checking" ? (zh ? "核对中…" : "Checking…") : (zh ? "核对模型与工具" : "Check models & tools")}
      </button>
    </div>
    <p className={"lp-refresh-status" + (status === "error" ? " is-error" : "")} role="status">
      {status === "error" ? (zh ? "未能读取完整目录，保留上次核对的数字。请稍后重试。" : "The catalog could not be verified. Previous counts are shown. Try again later.")
        : status === "done" && (zh ? `服务端目录有 ${variantCount(counts)} 个模型版本，${counts.enabled} 个启用了推理，另有 ${counts.tools} 个工具。`
          : `Server catalog has ${variantCount(counts)} variants, ${counts.enabled} enabled for inference, and ${counts.tools} tools.`)}
    </p>
  </div>;
}

export function CatalogBreakdown({ lang, counts }: { lang: Lang; counts: Coverage }) {
  const zh = lang === "zh";
  const kinds = [
    { key: "finetuned", n: counts.finetuned, label: zh ? "微调模型" : "Fine-tuned models" },
    { key: "pretrained", n: counts.pretrained, label: zh ? "预训练模型" : "Pretrained models" },
    { key: "foundation", n: counts.foundation, label: zh ? "基础模型" : "Backbones" },
    { key: "trained", n: counts.trained, label: zh ? "独立训练模型" : "Trained models" },
  ].filter(item => item.n > 0);
  return <div id="model-access" tabIndex={-1} className="lp-breakdown">
    <h2>{zh ? "服务端模型" : "Server models"}</h2>
    <div className="lp-track" aria-hidden="true">
      {kinds.map(k => <span key={k.key} data-kind={k.key} style={{ flex: k.n }}/>)}
    </div>
    <ul>{kinds.map(k => <li key={k.key}>
      <LangLink to={"/models?source=platform&kind=" + k.key}>
        <span className="lp-key" data-kind={k.key}/>{k.label} <strong>{k.n}</strong><Arrow />
      </LangLink>
    </li>)}</ul>
    <p>{zh
      ? `不同骨干或权重单独计数。${counts.enabled} 个版本已启用推理，使用时需满足依赖和额度要求。`
      : `Different backbones or weights count separately. ${counts.enabled} variants are enabled for inference, subject to runtime and quota limits.`}</p>
    <LangLink className="lp-profiles" to={profileCatalog.route}>
      {zh ? `另有 ${profileCatalog.count} 个 Pfam 模型可在浏览器运行` : `Explore ${profileCatalog.count} additional Pfam profiles in your browser`}<Arrow />
    </LangLink>
  </div>;
}
