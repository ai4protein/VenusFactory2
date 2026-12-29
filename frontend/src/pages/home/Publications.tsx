import { useEffect, useRef, useState } from "react";
import { Arrow } from "./Arrow";

const PAPER = "https://arxiv.org/abs/2603.27303";
export const PUBLICATIONS = [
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

const AUTHORS = [
  "Yang Tan", "Lingrong Zhang", "Mingchen Li", "Yuanxi Yu", "Bozitao Zhong", "Bingxin Zhou", "Nanqing Dong", "Liang Hong",
];

export function PlatformCitation({ lang }: { lang: "en" | "zh" }) {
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

  const block = useRef<HTMLElement>(null);
  const [state, setState] = useState<"idle" | "copying" | "copied" | "manual">("idle");
  useEffect(() => {
    if (state !== "copied") return;
    const timer = window.setTimeout(() => setState("idle"), 3200);
    return () => window.clearTimeout(timer);
  }, [state]);

  async function copy() {
    setState("copying");
    try {
      await navigator.clipboard.writeText(bibtex);
      setState("copied");
    } catch {
      // Plain HTTP, managed browsers and denied permissions can all block
      // the clipboard. Leave the original BibTeX visible and selectable.
      const code = block.current;
      setState("manual");
      if (!code) return;
      code.focus({ preventScroll: true });
      const range = document.createRange();
      range.selectNodeContents(code);
      const selection = window.getSelection();
      selection?.removeAllRanges();
      selection?.addRange(range);
    }
  }
  const action = zh ? "复制 BibTeX" : "Copy BibTeX";
  const confirmation = zh ? "已复制" : "Copied";
  return <section className="landing-citation landing-wrap" id="cite" tabIndex={-1} aria-labelledby="citation-title">
    <div className="lp-reference">
      <p className="landing-eyebrow">{zh ? "平台预印本" : "Platform preprint"}</p>
      <h2 id="citation-title">{zh ? "引用平台论文" : "Cite VenusFactory2"}</h2>
      <h3><a href={paper.href} target="_blank" rel="noreferrer">{paper.title} <Arrow diagonal /></a></h3>
      <p className="landing-authors">{AUTHORS.join(", ")}</p>
      <a className="landing-record" href={paper.href} target="_blank" rel="noreferrer">arXiv:2603.27303 · 2026</a>
    </div>
    <div className="lp-bib-panel">
      <div className="lp-bib-actions">
        <span>VenusFactory2.bib</span>
        <a className="landing-bib" download="VenusFactory2.bib" aria-label={zh ? "下载 BibTeX" : "Download BibTeX"}
          href={"data:text/plain;charset=utf-8," + encodeURIComponent(bibtex)}>
          <svg width="16" height="16" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
            <path d="M10 2v11m-4-4 4 4 4-4M3 13v4h14v-4"/>
          </svg>
          {zh ? "下载" : "Download"}
        </a>
        <button type="button" className="lp-bib-copy" onClick={copy} disabled={state === "copying"}
          aria-label={action} aria-describedby="lp-bib-status" aria-controls="platform-bibtex">
          <svg width="16" height="16" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
            {state === "copied" ? <path d="M2 10l5 5L18 4"/> : <>
              <rect x="6" y="6" width="11" height="12" rx="1.5"/><path d="M3 14H2V2h11v1.5"/>
            </>}
          </svg>
          {state === "copied" ? confirmation : action}
        </button>
      </div>
      <p role="status" id="lp-bib-status" className={"lp-bib-status" + (state === "manual" ? " manual" : "")}>
        {state === "manual" ? (zh ? "自动复制受限。请复制下方文本，或下载 .bib 文件。" : "Clipboard unavailable. Copy the text below or download the .bib file.")
          : state === "copied" && confirmation}
      </p>
      <pre><code id="platform-bibtex" ref={block} tabIndex={0} lang="en" translate="no">{bibtex}</code></pre>
    </div>
  </section>;
}

export function PublicationCarousel({ lang, title, label }: { lang: "en" | "zh"; title: string; label: string }) {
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
  return <section className="landing-publications landing-wrap" id="publications" tabIndex={-1} aria-labelledby="landing-pubs-title">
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
