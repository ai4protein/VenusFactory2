import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useLang } from "../lib/i18n";
import { ModeLinkIcon } from "../components/ChatModeIcon";
import { LanguageSwitch } from "../components/LanguageSwitch";
import { LangLink } from "../components/LangLink";
import { QuotaDialog } from "../components/QuotaDialog";
import { openQuotaRequest } from "../lib/onlineQuota";
import { useDocumentMeta } from "../lib/useDocumentMeta";
import { LOGO_VENUS_URL } from "../lib/brandAssets";
import proteinFigure from "../assets/home-crambin-ribbon.png";
import { profileDestination } from "../profiles/intro";
import { needsPageLoad } from "../lib/routeRecovery";
import { usePageAnchor } from "../lib/usePageAnchor";
import { usePortalReturn } from "./home/usePortalReturn";
import { Arrow } from "./home/Arrow";
import { CatalogBreakdown, CoverageStrip, usePlatformCoverage } from "./home/Coverage";
import { PlatformCitation, PublicationCarousel, PUBLICATIONS } from "./home/Publications";
import { RESOURCE_TARGETS, SourceDirectory } from "./home/SourceDirectory";
import type { Coverage } from "../lib/platformCoverage";
import "./HomePage.css";
import "./home/Resources.css";

const ANCHORS = ["catalog-search", "resources", "tools", "model-access", "cite", "publications", "top", ...RESOURCE_TARGETS];

const GITHUB = "https://github.com/ai4protein/VenusFactory2";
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
    title: "AI research workspace for protein engineering",
    searchLabel: "Search models and tools", search: "Search", examples: "Examples", guides: "User guides",
    method: "X-ray diffraction", resolution: "Resolution", skip: "Skip to search", cite: "Cite the platform",
    lede: "Search protein models and tools, trace a finding to the literature or review a research project with its code and evidence.",
    academic: "Free for academic use", credit: "Request extra credits", maintained: "Shanghai Jiao Tong University · Shanghai Innovation Institute",
    nav: "Main navigation", chat: "Chat", models: "Model Plaza", papers: "Publications", manual: "Manual", start: "Start a chat",
    helix: "α-helix", sheet: "β-sheet", loop: "Loop", residues: "46 residues",
    structureAlt: "Crambin ribbon structure from PDB 1CRN with teal helices, gold beta sheets and slate loops",
    modes: "Research modes", local: "Local only",
    agentTitle: "Ask a question", agentLead: "Look up a database record, compare sources and ask follow-up questions about a result.",
    scientistTitle: "Develop a method", scientistLead: "Start from a research question. Compare methods, track revisions and inspect evaluation records.",
    researcherTitle: "Get a protein report", researcherLead: "Read a report that connects each topic to papers, database records and supporting files.",
    featured: "Featured models", browse: "All models",
    loopLabel: "Scientist · RSI", loopTitle: "How Scientist works",
    loopLead: "Scientist uses results from one round to revise the next. Run a project locally or explore published examples with code, evaluation records and reports.",
    steps: [
      ["Frame the question", "Set the scope, available data and evaluation criteria."],
      ["Choose a comparison", "Define a baseline and decide which observations will test the method."],
      ["Run and revise", "Compare results, inspect failures and revise the plan."],
      ["Review the evidence", "Check the limits of the findings and whether the work can be reproduced."],
    ],
    cases: "Browse RSI projects", pubLabel: "AI4Protein", licence: "Non-commercial license", back: "Back to top",
  },
  zh: {
    title: "蛋白质工程 AI 科研工作台",
    searchLabel: "搜索模型与工具", search: "检索", examples: "示例", guides: "使用指南",
    method: "X 射线衍射", resolution: "分辨率", skip: "跳到检索", cite: "引用平台论文",
    lede: "检索蛋白质模型与分析工具，查阅文献和数据库记录，获取附有来源的研究报告与项目文件。",
    academic: "学术免费使用", credit: "申请额外额度", maintained: "上海交通大学 · 上海创智学院",
    nav: "主导航", chat: "对话", models: "模型广场", papers: "研究论文", manual: "使用手册", start: "开始对话",
    helix: "α 螺旋", sheet: "β 折叠", loop: "环区", residues: "46 个残基",
    structureAlt: "Crambin 带状结构，来自 PDB 1CRN，青绿色为螺旋，金色为折叠，灰蓝色为环区",
    modes: "研究模式", local: "仅本地可用",
    agentTitle: "提问与分析", agentLead: "按名称或编号查询数据库，比较不同来源的记录，围绕结果继续提问。",
    scientistTitle: "开发新方法", scientistLead: "提出研究问题，比较不同方法，跟踪每轮实验、方案修订与评审结果。",
    researcherTitle: "获取蛋白质报告", researcherLead: "按子课题整合文献和数据库记录，查看带有引文、证据与配套文件的报告。",
    featured: "精选模型", browse: "全部模型",
    loopLabel: "Scientist · 递归自改进", loopTitle: "Scientist 如何开展研究",
    loopLead: "Scientist 根据前一轮的评估结果修订研究方案。你可以在本地开展研究，也可以在线查阅公开案例，下载代码、评估记录和研究报告。",
    steps: [
      ["明确研究问题", "说明研究范围、可用材料和评价标准。"],
      ["制定对照方案", "选定基线方法，明确哪些数据用于检验结果。"],
      ["执行与修订", "比较本轮结果与基线，分析失败原因，调整后续计划。"],
      ["评审研究证据", "检查结论的适用范围，以及项目材料能否支持复现。"],
    ],
    cases: "浏览 RSI 项目", pubLabel: "AI4Protein", licence: "非商用许可", back: "返回顶部",
  },
};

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
  useDocumentMeta({ title: `VenusFactory2 — ${t.title}`, description: t.lede, keywords: "RSI, recursive self-improvement, protein engineering, AI agents, VenusFactory2, ProSST, VenusREM, VenusVaccine, ProtSolM, VenusX" });
  const modes = [
    { name: "Agent", title: t.agentTitle, lead: t.agentLead, mode: "agent" },
    { name: "Scientist", title: t.scientistTitle, lead: t.scientistLead, mode: "scientist" },
    { name: "Researcher", title: t.researcherTitle, lead: t.researcherLead, mode: "researcher" },
  ] as const;
  return <div className="landing" lang={lang} id="top" tabIndex={-1} onClickCapture={event => {
    if (event.target instanceof Element && event.target.closest('a[href^="/"]')) visit.remember();
  }}>
    <QuotaDialog />
    <a className="landing-skip" href="#catalog-search">{t.skip}</a>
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
        <LangLink to="/agent/chat">{t.chat}</LangLink>
        <LangLink to="/models">{t.models}</LangLink>
        <a href="#sources">{lang === "zh" ? "数据库" : "Databases"}</a>
        <a href="#publications">{t.papers}</a>
        <LangLink to="/manual/index">{t.manual}</LangLink>
        <a href={GITHUB} target="_blank" rel="noreferrer">GitHub<Arrow diagonal /></a>
      </nav>
      <LanguageSwitch variant="pill" />
    </header>

    <main>
      <section className="landing-intro" aria-labelledby="landing-title">
        <div className="landing-hero landing-wrap">
          <div className="landing-hero-copy">
            <p className="landing-eyebrow">AI4Protein</p>
            <h1 id="landing-title" aria-label={t.title}>
              {lang === "en" ? <>AI research workspace<br />for <em>protein engineering</em></>
                : <>蛋白质工程 <em>AI 科研工作台</em></>}
            </h1>
            <p className="landing-lede">{t.lede}</p>
            <CatalogSearch lang={lang} visit={visit}/>
            <div className="landing-actions">
              <LangLink to="/agent/chat" className="landing-button">{t.start}<Arrow /></LangLink>
              <LangLink to="/manual/start" className="landing-text-link">{GUIDES[0][lang]}</LangLink>
              <a href="#cite" className="landing-text-link">{t.cite}</a>
            </div>
          </div>
          <figure className="landing-science">
            <div className="landing-structure">
              <svg className="landing-registration" aria-hidden="true" viewBox="0 0 500 320">
                <path d="M12 24V12h12m452 0h12v12M12 296v12h12m452 0h12v-12" />
                <path d="M239 12h22M239 308h22" />
              </svg>
              <img src={proteinFigure} width={868} height={697} alt={t.structureAlt} loading="eager" />
              <svg className="landing-leaders" aria-hidden="true" viewBox="0 0 500 320" fill="none">
                <path d="M125 117 82 74H16 M324 114 365 63H464 M365 220 409 264H482" />
                <rect x="121.5" y="113.5" width="7" height="7" />
                <rect x="320.5" y="110.5" width="7" height="7" />
                <rect x="361.5" y="216.5" width="7" height="7" />
              </svg>
              <span className="landing-helix">{t.helix}</span>
              <span className="landing-sheet">{t.sheet}</span>
              <span className="landing-loop-label">{t.loop}</span>
            </div>
            <figcaption>
              <a href="https://www.rcsb.org/structure/1CRN" target="_blank" rel="noreferrer">Crambin · PDB 1CRN<Arrow diagonal /></a>
              <span>{t.method}</span>
            <span title={t.resolution}>1.50 Å</span>
            <span>{t.residues}</span>
            </figcaption>
          </figure>
        </div>
      </section>
      <CoverageStrip lang={lang} coverage={coverage} />
      <section className="landing-modes landing-wrap" aria-label={t.modes}>
        {modes.map(mode => {
          const localOnly = mode.mode === "scientist" && !scientistAvailable;
          const content = <>
            <div className="landing-mode-top">
              <ModeLinkIcon slug={mode.mode} />
              <h2>{mode.name}</h2>
              {localOnly ? <span>{t.local}</span> : <Arrow />}
            </div>
            <h3>{mode.title}</h3>
            <p>{mode.lead}</p>
          </>;
          return localOnly
            ? <article key={mode.name} className="landing-mode" aria-disabled="true">{content}</article>
            : <LangLink key={mode.name} to={`/agent/chat?mode=${mode.mode}`} className="landing-mode">{content}</LangLink>;
        })}
      </section>

      <ResearchDirectory lang={lang} counts={coverage.snapshot.counts} />
      <ToolCategories lang={lang} />
      <SourceDirectory lang={lang} />

      <section className="landing-loop" aria-labelledby="landing-loop-title">
        <div className="landing-wrap">
          <div className="lp-process-intro">
            <p className="landing-eyebrow">{t.loopLabel}</p>
            <h2 id="landing-loop-title">{t.loopTitle}</h2>
            <p>{t.loopLead}</p>
            <div className="lp-process-links">
              <LangLink to="/models/rsi" className="landing-text-link">{t.cases}<Arrow /></LangLink>
              <LangLink to="/manual/scientist" className="landing-text-link">{lang === "zh" ? "Scientist 手册" : "Scientist guide"}<Arrow /></LangLink>
            </div>
          </div>
          <ol>{t.steps.map(([title, detail], i) => <li key={title}>
            <span aria-hidden="true">0{i + 1}</span>
            <div><h3>{title}</h3><p>{detail}</p></div>
          </li>)}</ol>
        </div>
      </section>
      <Guides lang={lang} />
      <PublicationCarousel lang={lang} title={t.papers} label={t.pubLabel} />
      <PlatformCitation lang={lang} />
    </main>
    <footer className="landing-footer landing-wrap">
      <div><span>VenusFactory<sup>2</sup></span><p>{t.maintained}</p></div>
      <div className="landing-footer-links">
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
          <th role="columnheader" scope="col">{zh ? "相关论文" : "Publication"}</th>
        </tr></thead>
        <tbody role="rowgroup">{MODELS.map(model => {
          const paper = PUBLICATIONS.find(pub => pub.name === model.name);
          return <tr role="row" key={model.name}>
            <th role="rowheader" scope="row"><LangLink to={`/models?q=${encodeURIComponent(model.name)}`}>{model.name}</LangLink></th>
            <td role="cell">{model[lang]}</td>
            <td role="cell">{paper && <a href={paper.href} target="_blank" rel="noreferrer" aria-label={paper.venue + " · " + paper.title}>
              {paper.venue}<Arrow diagonal />
            </a>}</td>
          </tr>;
        })}</tbody>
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
