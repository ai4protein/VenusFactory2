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
import "./HomePage.css";

const GITHUB = "https://github.com/ai4protein/VenusFactory2";
const PAPER = "https://arxiv.org/abs/2603.27303";
const MODELS = [
  { name: "ProSST", en: "Structure-aware mutation scoring", zh: "结合结构的突变评分" },
  { name: "VenusREM", en: "Mutation effect prediction", zh: "突变效应预测" },
  { name: "VenusVaccine", en: "Immunogenicity", zh: "免疫原性预测" },
  { name: "ProtSolM", en: "Protein solubility", zh: "蛋白质溶解度预测" },
  { name: "VenusX", en: "Functional residues", zh: "功能残基识别" },
];

const GUIDES = [
  { key: "start", en: "Getting started", zh: "快速上手" },
  { key: "data", en: "Data sources and literature", zh: "数据来源与文献检索" },
  { key: "researcher", en: "Reports and references", zh: "科研报告与参考文献" },
  { key: "rsi-plaza", en: "Research projects and files", zh: "研究项目与配套文件" },
];

const COPY = {
  en: {
    title: "AI research workspace for protein engineering",
    searchLabel: "Search models and tools", search: "Search", examples: "Examples", guides: "User guides",
    method: "X-ray diffraction", resolution: "Resolution", skip: "Skip to search", cite: "Cite the platform",
    lede: "Find literature, compare models and review the evidence behind a protein report.",
    academic: "Free for academic use", credit: "Request extra credits", maintained: "Shanghai Jiao Tong University · Shanghai Innovation Institute",
    nav: "Main navigation", chat: "Chat", models: "Model Plaza", papers: "Publications", manual: "Manual", start: "Start a chat",
    helix: "α-helix", sheet: "β-sheet", loop: "Loop", residues: "46 residues",
    structureAlt: "Crambin ribbon structure from PDB 1CRN with teal helices, gold beta sheets and slate loops",
    modes: "Research modes", local: "Local only",
    agentTitle: "Ask a question", agentLead: "Search databases, use tools and interpret results in a conversation.",
    scientistTitle: "Develop a method", scientistLead: "Set a goal and supply data. Follow experiments, revisions and review.",
    researcherTitle: "Get a protein report", researcherLead: "Combine literature, database records and predictions in a cited report.",
    featured: "Featured models", browse: "All models",
    loopLabel: "Scientist · RSI", loopTitle: "How Scientist works",
    loopLead: "Each round uses the results of the last. Download the project as a ZIP with code, evaluation evidence and a report.",
    steps: ["Define the goal", "Plan experiments", "Run and revise", "Review the evidence"],
    cases: "Browse RSI projects", pubLabel: "AI4Protein", licence: "Non-commercial license", back: "Back to top",
  },
  zh: {
    title: "蛋白质工程 AI 科研工作台",
    searchLabel: "搜索模型与工具", search: "检索", examples: "示例", guides: "使用指南",
    method: "X 射线衍射", resolution: "分辨率", skip: "跳到检索", cite: "引用平台论文",
    lede: "检索文献，比较模型，查阅蛋白质研究报告及其证据来源。",
    academic: "学术免费使用", credit: "申请额外额度", maintained: "上海交通大学 · 上海创智学院",
    nav: "主导航", chat: "对话", models: "模型广场", papers: "研究论文", manual: "使用手册", start: "开始对话",
    helix: "α 螺旋", sheet: "β 折叠", loop: "环区", residues: "46 个残基",
    structureAlt: "Crambin 带状结构，来自 PDB 1CRN，青绿色为螺旋，金色为折叠，灰蓝色为环区",
    modes: "研究模式", local: "仅本地可用",
    agentTitle: "提问与分析", agentLead: "查询数据库，调用工具并解读分析结果。",
    scientistTitle: "开发新方法", scientistLead: "设定目标，跟踪每轮实验、调整和评审。",
    researcherTitle: "获取蛋白质报告", researcherLead: "整合文献与预测结果，生成含引用的报告。",
    featured: "精选模型", browse: "全部模型",
    loopLabel: "Scientist · 递归自改进", loopTitle: "Scientist 如何开展研究",
    loopLead: "根据每轮实验结果调整下一轮计划。项目仓库可打包为 ZIP 下载，包含代码、评估依据和研究报告。",
    steps: ["明确目标", "制定实验计划", "执行并修订", "审查证据"],
    cases: "浏览 RSI 项目", pubLabel: "AI4Protein", licence: "非商用许可", back: "返回顶部",
  },
};

const PUBLICATIONS = [
  {
    "name": "VenusFactory2",
    "venue": "arXiv · 2026 · Preprint",
    "title": "Self-evolving AI agents for protein discovery and directed evolution",
    "href": PAPER
  },
  {
    "name": "VenusRAR",
    "venue": "arXiv · 2026 · Preprint",
    "title": "Rank-and-Reason: Multi-Agent Collaboration Accelerates Zero-Shot Protein Mutation Prediction",
    "href": "https://arxiv.org/abs/2602.00197"
  },
  {
    "name": "VenusX",
    "venue": "ICLR · 2026",
    "title": "VenusX: Unlocking Fine-Grained Functional Understanding of Proteins",
    "href": "https://openreview.net/forum?id=zcmL592XRG"
  },
  {
    "name": "VenusFactory",
    "venue": "ACL Demo · 2025",
    "title": "VenusFactory: An Integrated System for Protein Engineering with Data Retrieval and Language Model Fine-Tuning",
    "href": "https://aclanthology.org/2025.acl-demo.23/"
  },
  {
    "name": "VenusREM",
    "venue": "Bioinformatics · 2025",
    "title": "From high-throughput evaluation to wet-lab studies: advancing mutation effect prediction with a retrieval-enhanced model",
    "href": "https://doi.org/10.1093/bioinformatics/btaf189"
  },
  {
    "name": "VenusVaccine",
    "venue": "ICLR · 2025",
    "title": "Immunogenicity Prediction with Dual Attention Enables Vaccine Target Selection",
    "href": "https://openreview.net/forum?id=hWmwL9gizZ"
  },
  {
    "name": "ProtSSN",
    "venue": "eLife · 2025",
    "title": "Semantical and geometrical protein encoding toward enhanced bioactivity and thermostability",
    "href": "https://elifesciences.org/articles/98033"
  },
  {
    "name": "ProSST",
    "venue": "NeurIPS · 2024",
    "title": "ProSST: Protein Language Modeling with Quantized Structure and Disentangled Attention",
    "href": "https://proceedings.neurips.cc/paper_files/paper/2024/file/3ed57b293db0aab7cc30c44f45262348-Paper-Conference.pdf"
  },
  {
    "name": "ProtLOCA",
    "venue": "IEEE BIBM · 2024",
    "title": "Protein Representation Learning with Sequence Information Embedding: Does it Always Lead to a Better Performance?",
    "href": "https://doi.org/10.1109/BIBM62325.2024.10822035"
  },
  {
    "name": "ProtSolM",
    "venue": "IEEE BIBM · 2024",
    "title": "PROTSOLM: Protein Solubility Prediction with Multi-Modal Features",
    "href": "https://ieeexplore.ieee.org/document/10822310"
  },
  {
    "name": "CPDiffusion-SS",
    "venue": "IEEE BIBM · 2024",
    "title": "Secondary Structure-Guided Novel Protein Sequence Generation with Latent Graph Diffusion",
    "href": "https://ieeexplore.ieee.org/document/10822117"
  },
  {
    "name": "PETA",
    "venue": "Journal of Cheminformatics · 2024",
    "title": "PETA: evaluating the impact of protein transfer learning with sub-word tokenization on downstream applications",
    "href": "https://link.springer.com/article/10.1186/s13321-024-00884-3"
  }
];

export function HomePage({ scientistAvailable }: { scientistAvailable: boolean }) {
  const { lang } = useLang();
  const t = COPY[lang];
  const [menuOpen, setMenuOpen] = useState(false);
  const toggle = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!menuOpen) return;
    const closeOutside = (event: MouseEvent) => {
      const header = toggle.current?.closest("header");
      if (event.target instanceof Node && !header?.contains(event.target)) setMenuOpen(false);
    };
    document.addEventListener("click", closeOutside);
    return () => document.removeEventListener("click", closeOutside);
  }, [menuOpen]);
  useDocumentMeta({ title: `VenusFactory2 — ${t.title}`, description: t.lede, keywords: "RSI, recursive self-improvement, protein engineering, AI agents, VenusFactory2, ProSST, VenusREM, VenusVaccine, ProtSolM, VenusX" });
  const modes = [
    { name: "Agent", title: t.agentTitle, lead: t.agentLead, mode: "agent" },
    { name: "Scientist", title: t.scientistTitle, lead: t.scientistLead, mode: "scientist" },
    { name: "Researcher", title: t.researcherTitle, lead: t.researcherLead, mode: "researcher" },
  ] as const;
  return <div className="landing" lang={lang} id="top">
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
            <CatalogSearch lang={lang}/>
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

      <ResearchDirectory lang={lang}/>

      <section className="landing-loop" aria-labelledby="landing-loop-title">
        <div className="landing-wrap">
          <div>
            <p className="landing-eyebrow">{t.loopLabel}</p>
            <h2 id="landing-loop-title">{t.loopTitle}</h2>
            <p>{t.loopLead}</p>
            <LangLink to="/models/rsi" className="landing-text-link">{t.cases}<Arrow /></LangLink>
          </div>
          <ol>{t.steps.map((step, i) => <li key={step}>
            <span aria-hidden="true">0{i + 1}</span>{step}
          </li>)}</ol>
        </div>
      </section>
      <PublicationCarousel lang={lang} title={t.papers} label={t.pubLabel} />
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

function CatalogSearch({ lang }: { lang: "en" | "zh" }) {
  const navigate = useNavigate();
  const t = COPY[lang];
  const action = `/${lang}/models`;
  return <form className="landing-search" role="search" method="get" action={action}
    aria-label={t.searchLabel} onSubmit={event => {
      event.preventDefault();
      const q = String(new FormData(event.currentTarget).get("q") || "").trim();
      navigate(q ? action + "?" + new URLSearchParams({ q }) : action);
    }}>
    <div className="landing-search-input">
      <svg aria-hidden="true" width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor"
        strokeWidth="1.7" strokeLinecap="round"><circle cx="10.5" cy="10.5" r="7.5"/><path d="m16 16 5 5"/></svg>
      <input id="catalog-search" type="search" name="q" aria-label={t.searchLabel} maxLength={200} placeholder={t.searchLabel}/>
      <button type="submit">{t.search}</button>
    </div>
    <div className="landing-examples">
      <span>{t.examples}</span>
      {["ProSST", "ProtSolM", "VenusX"].map(name =>
        <LangLink key={name} to={`/models?q=${name}`}>{name}</LangLink>)}
    </div>
  </form>;
}

function ResearchDirectory({ lang }: { lang: "en" | "zh" }) {
  const t = COPY[lang];
  const zh = lang === "zh";
  return <div className="landing-directory landing-wrap" id="resources">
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
    <section className="landing-guides" aria-labelledby="landing-guides-title">
      <div className="landing-section-heading">
        <h2 id="landing-guides-title">{t.guides}</h2>
        <LangLink to="/manual/index" className="landing-text-link">{t.manual}<Arrow /></LangLink>
      </div>
      <nav aria-labelledby="landing-guides-title">
        {GUIDES.map(guide => <LangLink key={guide.key} to={`/manual/${guide.key}`}>
          {guide[lang]}<Arrow />
        </LangLink>)}
      </nav>
      <div className="landing-academic">
        <span>{t.academic}</span>
        <button type="button" onClick={openQuotaRequest}>{t.credit}<Arrow diagonal /></button>
      </div>
    </section>
  </div>;
}

const AUTHORS = [
  "Yang Tan", "Lingrong Zhang", "Mingchen Li", "Yuanxi Yu", "Bozitao Zhong", "Bingxin Zhou", "Nanqing Dong", "Liang Hong",
];

function PlatformCitation({ lang }: { lang: "en" | "zh" }) {
  const paper = PUBLICATIONS[0];
  const zh = lang === "zh";
  const bibtex = `@misc{tan2026venusfactory2,
  title = {${paper.title.replace("AI agents", "{AI} agents")}},
  author = {${AUTHORS.join(" and ")}},
  year = {2026},
  eprint = {2603.27303},
  archivePrefix = {arXiv},
  primaryClass = {cs.AI},
  url = {${paper.href}}
}
`;
  return <section className="landing-citation" id="cite" aria-labelledby="citation-title">
    <div>
      <p className="landing-eyebrow">{zh ? "平台预印本" : "Platform preprint"}</p>
      <h2 id="citation-title"><a href={paper.href} target="_blank" rel="noreferrer">{paper.title} <Arrow diagonal /></a></h2>
      <p className="landing-authors">{AUTHORS.join(", ")}</p>
      <a className="landing-record" href={paper.href} target="_blank" rel="noreferrer">arXiv:2603.27303 · 2026</a>
    </div>
    <a className="landing-bib" download="VenusFactory2.bib"
      href={"data:text/plain;charset=utf-8," + encodeURIComponent(bibtex)}>
      <svg width="16" height="16" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
        <path d="M10 2v11m-4-4 4 4 4-4M3 13v4h14v-4"/>
      </svg>
      {zh ? "下载 BibTeX" : "Download BibTeX"}
    </a>
  </section>;
}

function PublicationCarousel({ lang, title, label }: { lang: "en" | "zh"; title: string; label: string }) {
  const rail = useRef<HTMLDivElement>(null);
  const [edges, setEdges] = useState({ previous: false, next: true });
  const zh = lang === "zh";
  function updateEdges() {
    const el = rail.current;
    if (el) setEdges({ previous: el.scrollLeft > 2, next: el.scrollLeft + el.clientWidth < el.scrollWidth - 2 });
  }
  useEffect(() => {
    const el = rail.current;
    if (!el) return;
    updateEdges();
    const observer = new ResizeObserver(updateEdges);
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  function move(direction: number) {
    const el = rail.current, card = el?.firstElementChild;
    if (!el || !card) return;
    const gap = parseFloat(getComputedStyle(el).columnGap || '0');
    const stride = card.getBoundingClientRect().width + gap;
    const count = Math.max(1, Math.round((el.clientWidth + gap) / stride));
    el.scrollBy({ left: direction * stride * count, behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth' });
  }
  return <section className="landing-publications landing-wrap" id="publications" aria-labelledby="landing-pubs-title">
    <PlatformCitation lang={lang}/>
    <div className="landing-section-heading"><div><p className="landing-eyebrow">{label}</p><h2 id="landing-pubs-title">{title}</h2></div>
      <div className="landing-pub-controls" role="group" aria-label={zh ? '浏览研究论文' : 'Browse publications'}>
        <button type="button" aria-label={zh ? '上一组论文' : 'Previous publications'} aria-controls="landing-publication-rail" disabled={!edges.previous} onClick={() => move(-1)}><span className="landing-pub-previous"><Arrow /></span></button>
        <button type="button" aria-label={zh ? '下一组论文' : 'Next publications'} aria-controls="landing-publication-rail" disabled={!edges.next} onClick={() => move(1)}><Arrow /></button>
      </div>
    </div>
    <div ref={rail} id="landing-publication-rail" className="landing-publication-list" role="region" aria-label={zh ? '论文卡片，可左右滚动' : 'Publication cards, scroll horizontally'} tabIndex={0} onScroll={updateEdges}
      onKeyDown={event => { if (event.target !== event.currentTarget) return; if (event.key === 'ArrowRight' || event.key === 'ArrowLeft') { event.preventDefault(); move(event.key === 'ArrowRight' ? 1 : -1); } }}>
      {PUBLICATIONS.slice(1).map(pub => <a key={pub.href} href={pub.href} target="_blank" rel="noreferrer"><span className="landing-pub-meta"><strong>{pub.name}</strong><span className="landing-pub-venue">{pub.venue}</span></span><h3>{pub.title}</h3><Arrow diagonal /></a>)}
    </div>
  </section>;
}

function Arrow({ diagonal = false }: { diagonal?: boolean }) {
  return <svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">{diagonal ? <path d="M6 18 18 6M6 6h12v12" /> : <path d="M4 12h16m-6-6 6 6-6 6" />}</svg>;
}
