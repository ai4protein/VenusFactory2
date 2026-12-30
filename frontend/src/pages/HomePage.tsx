import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useLang } from "../lib/i18n";
import { ModeLinkIcon } from "../components/ChatModeIcon";
import { LanguageSwitch } from "../components/LanguageSwitch";
import { LangLink } from "../components/LangLink";
import { QuotaDialog } from "../components/QuotaDialog";
import { openQuotaRequest } from "../lib/onlineQuota";
import { useDocumentMeta } from "../lib/useDocumentMeta";
import { LOGO_VENUS_URL } from "../lib/brandAssets";
import { browserUuid } from "../lib/browserUuid";
import { ProteinViewer } from "./home/ProteinViewer";
import { researchModes } from "./home/researchModes";
import { profileDestination } from "../profiles/intro";
import { needsPageLoad } from "../lib/routeRecovery";
import { usePageAnchor } from "../lib/usePageAnchor";
import { usePortalReturn } from "./home/usePortalReturn";
import { Arrow } from "./home/Arrow";
import { CatalogBreakdown, CatalogStatus, CoverageStrip, usePlatformCoverage } from "./home/Coverage";
import { PAPER, PlatformCitation } from "./home/Publications";
import { SupportedModels } from "./home/SupportedModels";
import { RESOURCE_TARGETS, SourceDirectory } from "./home/SourceDirectory";
import type { Coverage } from "../lib/platformCoverage";
import "./HomePage.css";
import "./home/Resources.css";

const directoryTargets = ["catalog-search", "resources", "tools", "model-access"];
const ANCHORS = [...directoryTargets, ...RESOURCE_TARGETS, "supported-models", "modes", "catalog", "cite", "top"];
const GITHUB = "https://github.com/ai4protein/VenusFactory2";
const HEADLINE = "Self-evolving AI agents for protein";

const MODELS = [
  { name: "ProSST", en: "Structure-aware mutation scoring", zh: "结合结构的突变评分" },
  { name: "VenusREM", en: "Mutation effect prediction", zh: "突变效应预测" },
  { name: "VenusVaccine", en: "Immunogenicity", zh: "免疫原性预测" },
  { name: "ProtSolM", en: "Protein solubility", zh: "蛋白质溶解度预测" },
  { name: "VenusX", en: "Functional residues", zh: "功能残基识别" },
];

const GUIDES = [
  { key: "start", en: "Getting started", zh: "快速上手", summary: "Choose a mode and open your first workspace.", cnSummary: "选择工作模式，了解对话和项目入口。" },
  { key: "data", en: "Data and literature", zh: "数据与文献", summary: "Find primary records and keep source identifiers.", cnSummary: "查找原始记录，保留来源编号与文献链接。" },
  { key: "researcher", en: "Reports and references", zh: "研究报告与引用", summary: "Check references and review the report files.", cnSummary: "核查报告中的证据和引文，查看配套文件。" },
  { key: "rsi-plaza", en: "Projects and files", zh: "研究项目与文件", summary: "Read the project notes and download an archive.", cnSummary: "浏览研究记录和评估依据，下载项目包。" },
];

const COPY = {
  en: {
    searchLabel: "Search models and tools", search: "Search", examples: "Examples", guides: "User guides",
    skip: "Skip to search", cite: "Cite", projects: "Research projects", databases: "Databases",
    lede: "Explore protein models, trace evidence to papers and databases, and compare research methods across revisions.",
    academic: "Free for academic use", credit: "Request extra credits", maintained: "Shanghai Jiao Tong University · Shanghai Innovation Institute",
    nav: "Main navigation", models: "Model Plaza", manual: "Manual", start: "Enter workspace",
    modes: "Three research modes", local: "Local only",
    featured: "Featured models", browse: "All models", licence: "Non-commercial license", back: "Back to top",
  },
  zh: {
    searchLabel: "搜索模型与工具", search: "检索", examples: "示例", guides: "使用指南",
    skip: "跳到检索", cite: "引用", projects: "研究项目", databases: "数据库",
    lede: "检索蛋白质模型，核对文献与数据库记录，查阅研究方案、对照结果和每轮修订。",
    academic: "学术免费使用", credit: "申请额外额度", maintained: "上海交通大学 · 上海创智学院",
    nav: "主导航", models: "模型广场", manual: "使用手册", start: "进入工作台",
    modes: "三种研究模式", local: "仅本地运行",
    featured: "精选模型", browse: "全部模型", licence: "非商用许可", back: "返回顶部",
  },
};

function PixelArrow({ down = false }: { down?: boolean }) {
  return <svg width="18" height="18" viewBox="0 0 16 16" fill="currentColor" shapeRendering="crispEdges" aria-hidden="true">
    <path d={down ? "M3 6h2v2H3zM5 8h2v2H5zM7 10h2v2H7zM9 8h2v2H9zM11 6h2v2h-2z"
      : "M8 2h2v2H8zm2 2h2v2h-2zm2 2h2v1h1v2h-1v1h-2V9H1V7h11zm-2 4h2v2h-2zm-2 2h2v2H8z"} />
  </svg>;
}

export function HomePage({ scientistAvailable }: { scientistAvailable: boolean }) {
  const { lang } = useLang();
  const t = COPY[lang];
  const coverage = usePlatformCoverage();
  usePageAnchor(ANCHORS);
  const visit = usePortalReturn();
  const [menuOpen, setMenuOpen] = useState(false);
  const toggle = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!menuOpen) return;
    const closeOutside = (event: MouseEvent) => {
      const header = toggle.current?.closest("header");
      if (event.target instanceof Node && !header?.contains(event.target)) setMenuOpen(false);
    };
    const wide = window.matchMedia("(min-width: 901px)");
    const closeOnResize = () => { if (wide.matches) setMenuOpen(false); };
    document.addEventListener("click", closeOutside);
    wide.addEventListener("change", closeOnResize);
    return () => {
      document.removeEventListener("click", closeOutside);
      wide.removeEventListener("change", closeOnResize);
    };
  }, [menuOpen]);
  const [draft] = useState(browserUuid);
  const modes = researchModes(lang, scientistAvailable, draft);
  const { hash, key } = useLocation();
  const requested = directoryTargets.includes(hash.slice(1));
  const [expanded, setExpanded] = useState(requested || !!visit.expanded);
  const indexButton = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (requested) setExpanded(true);
  }, [requested, key]);
  function showSearch() {
    setExpanded(true);
    requestAnimationFrame(() => {
      const input = document.getElementById("catalog-search");
      input?.focus({ preventScroll: true });
      input?.scrollIntoView({ block: "center" });
    });
  }
  useDocumentMeta({
    title: `VenusFactory2 — ${HEADLINE}`, description: t.lede,
    keywords: "protein engineering, research agents, protein models, literature, VenusFactory2, AI4Protein",
  });
  return <div className="landing" lang={lang} id="top" tabIndex={-1} onClickCapture={event => {
    if (event.target instanceof Element && event.target.closest('a[href^="/"]')) visit.remember();
  }}>
    <QuotaDialog />
    <button type="button" className="landing-skip" onClick={showSearch}>{t.skip}</button>
    <div className="landing-masthead">
    <header className="landing-nav landing-wrap" onKeyDown={event => {
      if (event.key === "Escape" && menuOpen) {
        setMenuOpen(false);
        toggle.current?.focus();
      }
    }}>
      <LangLink to="/" className="landing-brand" aria-label="VenusFactory2" onClick={() => setMenuOpen(false)}>
        <img src={LOGO_VENUS_URL} alt="" width={36} height={36} />
        <span>VenusFactory<sup>2</sup></span>
      </LangLink>
      <button type="button" className="landing-menu" ref={toggle} aria-label={t.nav}
        aria-expanded={menuOpen} aria-controls="landing-links" onClick={() => setMenuOpen(!menuOpen)}>
        <svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round">
          <path d={menuOpen ? "M5 5l14 14M19 5 5 19" : "M3 6h18M3 12h18M3 18h18"} />
        </svg>
      </button>
      <nav id="landing-links" data-open={menuOpen} aria-label={t.nav} onClick={() => setMenuOpen(false)}>
        <LangLink to="/models">{t.models}</LangLink>
        <LangLink to="/models/rsi">{t.projects}</LangLink>
        <Link to="#supported-models" aria-current={hash === "#supported-models" ? "location" : undefined}>
          {lang === "zh" ? "支持的模型" : "Supported Models"}
        </Link>
        <Link to="#databases" aria-current={RESOURCE_TARGETS.includes(hash.slice(1)) ? "location" : undefined}>{t.databases}</Link>
        <LangLink to="/manual/index">{t.manual}</LangLink>
        <Link to="#cite">{t.cite}</Link>
        <a className="landing-github" href={GITHUB} target="_blank" rel="noreferrer">GitHub<Arrow diagonal /></a>
      </nav>
      <LanguageSwitch variant="pill" />
    </header>
    </div>

    <main>
      <section className="landing-hero landing-wrap" aria-labelledby="landing-title">
        <div className="landing-hero-copy">
          <p className="landing-eyebrow"><span aria-hidden="true" />AI4Protein
            <a href={PAPER} target="_blank" rel="noreferrer">arXiv 2603.27303<Arrow diagonal /></a>
          </p>
          <h1 id="landing-title" lang="en">Self-evolving <span>AI agents for protein</span></h1>
          <p className="landing-lede">{t.lede}</p>
          <div className="landing-actions">
            <LangLink to={modes[0].to} className="landing-button">{t.start}<PixelArrow /></LangLink>
            <Link to="#modes" className="landing-text-link">{t.modes}<PixelArrow down /></Link>
          </div>
        </div>
        <ProteinViewer lang={lang} modes={modes} />
      </section>
      <CoverageStrip lang={lang} coverage={coverage} expanded={expanded} setExpanded={setExpanded}
        showSearch={showSearch} button={indexButton} />
      <div id="resource-panel" hidden={!expanded} className="lp-collection">
        <div className="landing-wrap lp-catalog-bar">
          <CatalogSearch lang={lang} visit={visit} />
          <CatalogStatus lang={lang} coverage={coverage} />
        </div>
        <ResearchDirectory lang={lang} counts={coverage.snapshot.counts} />
        <ToolCategories lang={lang} />
        <Guides lang={lang} />
        <div className="landing-wrap lp-fold-up">
          <button type="button" onClick={() => {
            setExpanded(false);
            indexButton.current?.focus();
          }}>{lang === "zh" ? "收起资源目录" : "Close resource directory"}<PixelArrow down /></button>
        </div>
      </div>

      <section id="modes" tabIndex={-1} className="landing-modes landing-wrap" aria-labelledby="landing-modes-title">
        <h2 id="landing-modes-title">{t.modes}</h2>
        <div className="landing-mode-list">
          {modes.map(mode => <LangLink key={mode.id} to={mode.to} data-mode={mode.id} data-entry="card"
            className="landing-mode">
            <div className="landing-mode-top">
              <ModeLinkIcon slug={mode.id} />
              <h3>{mode.name}</h3>
              {mode.localOnly && <span>{t.local}</span>}
            </div>
            <div className="landing-mode-detail"><strong>{mode.title}</strong><p>{mode.lead}</p></div>
            <span className="landing-mode-cta">{mode.action}<Arrow /></span>
          </LangLink>)}
        </div>
      </section>
      <SupportedModels lang={lang} coverage={coverage} memory={visit.models} />
      <SourceDirectory lang={lang} />
      <PlatformCitation lang={lang} />
    </main>
    <footer className="landing-footer landing-wrap">
      <div><span>VenusFactory<sup>2</sup></span><p>{t.maintained}</p></div>
      <div className="landing-footer-links">
        <button type="button" onClick={openQuotaRequest}>{t.credit}</button>
        <a href={GITHUB} target="_blank" rel="noreferrer">GitHub</a>
        <a href="https://huggingface.co/AI4Protein" target="_blank" rel="noreferrer">Hugging Face</a>
        <a href={`${GITHUB}/blob/main/LICENSE`} target="_blank" rel="noreferrer">{t.licence}</a>
        <a href="#top" aria-label={t.back}><Arrow /></a>
      </div>
    </footer>
  </div>;
}

function CatalogSearch({ lang, visit }: { lang: "en" | "zh"; visit: ReturnType<typeof usePortalReturn> }) {
  const navigate = useNavigate();
  const t = COPY[lang];
  const action = `/${lang}/models`;
  return <form className="landing-search" role="search" method="get" action={action}
    aria-label={t.searchLabel} onSubmit={event => {
      event.preventDefault();
      visit.remember();
      const q = String(new FormData(event.currentTarget).get("q") || "").trim();
      const profile = profileDestination(q);
      const destination = profile ? `/${lang}${profile}` : q ? action + "?" + new URLSearchParams({ q }) : action;
      if (needsPageLoad(destination)) window.location.assign(destination);
      else navigate(destination);
    }}>
    <div className="landing-search-input">
      <svg aria-hidden="true" width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor"
        strokeWidth="1.7" strokeLinecap="round"><circle cx="10.5" cy="10.5" r="7.5"/><path d="m16 16 5 5"/></svg>
      <input id="catalog-search" type="search" name="q" aria-label={t.searchLabel} maxLength={200} defaultValue={visit.term} placeholder={t.searchLabel}/>
      <button type="submit">{t.search}</button>
    </div>
    <div className="landing-examples">
      <span>{t.examples}</span>
      {["ProSST", "ProtSolM", "VenusX"].map(name =>
        <LangLink key={name} to={`/models?q=${name}`}>{name}</LangLink>)}
      <LangLink to="/models/profiles?profile=PF00041">PF00041</LangLink>
    </div>
  </form>;
}

function ResearchDirectory({ lang, counts }: { lang: "en" | "zh"; counts: Coverage }) {
  const t = COPY[lang];
  const zh = lang === "zh";
  return <div className="landing-directory landing-wrap" id="resources" tabIndex={-1}>
    <section className="landing-models" aria-labelledby="landing-models-title">
      <div className="landing-section-heading">
        <h2 id="landing-models-title">{t.featured}</h2>
        <LangLink to="/models" className="landing-text-link">{t.browse}<Arrow /></LangLink>
      </div>
      {/* Preserve native table semantics when rows switch to a grid on narrow screens. */}
      <table role="table" className="landing-model-list" aria-labelledby="landing-models-title">
        <thead role="rowgroup"><tr role="row">
          <th role="columnheader" scope="col">{zh ? "模型" : "Model"}</th>
          <th role="columnheader" scope="col">{zh ? "研究任务" : "Task"}</th>
        </tr></thead>
        <tbody role="rowgroup">{MODELS.map(model => <tr role="row" key={model.name}>
          <th role="rowheader" scope="row"><LangLink to={`/models?q=${encodeURIComponent(model.name)}`}>{model.name}<Arrow /></LangLink></th>
          <td role="cell">{model[lang]}</td>
        </tr>)}</tbody>
      </table>
    </section>
    <CatalogBreakdown lang={lang} counts={counts} />
  </div>;
}

function ToolCategories({ lang }: { lang: "en" | "zh" }) {
  const zh = lang === "zh";
  return <section className="lp-tools landing-wrap" id="tools" tabIndex={-1} aria-labelledby="lp-tools-title">
    <h2 id="lp-tools-title">{zh ? "分析与检索工具" : "Analysis and search tools"}</h2>
    <nav aria-labelledby="lp-tools-title">
      <LangLink to="/models?category=processing">{zh ? "数据处理" : "Data processing"}<Arrow /></LangLink>
      <LangLink to="/models?category=properties">{zh ? "理化性质" : "Molecular properties"}<Arrow /></LangLink>
      <LangLink to="/models?category=search">{zh ? "文献检索" : "Literature search"}<Arrow /></LangLink>
    </nav>
  </section>;
}

function Guides({ lang }: { lang: "en" | "zh" }) {
  const t = COPY[lang];
  const zh = lang === "zh";
  return <section className="lp-guides landing-wrap" aria-labelledby="landing-guides-title">
    <div className="landing-section-heading">
      <h2 id="landing-guides-title">{t.guides}</h2>
      <LangLink to="/manual/index" className="landing-text-link">{t.manual}<Arrow /></LangLink>
    </div>
    <nav aria-labelledby="landing-guides-title">
      {GUIDES.map(guide => <LangLink key={guide.key} to={`/manual/${guide.key}`}>
        <strong>{guide[lang]}<Arrow /></strong>
        <span>{zh ? guide.cnSummary : guide.summary}</span>
      </LangLink>)}
    </nav>
    <div className="landing-academic">
      <span>{t.academic}</span>
      <button type="button" onClick={openQuotaRequest}>{t.credit}<Arrow diagonal /></button>
    </div>
  </section>;
}
