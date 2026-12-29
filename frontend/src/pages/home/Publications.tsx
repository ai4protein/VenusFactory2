import { useEffect, useRef, useState } from "react";
import { Arrow } from "./Arrow";

export const PAPER = "https://arxiv.org/abs/2603.27303";
const paper = { title: "Self-evolving AI agents for protein discovery and directed evolution", href: PAPER };

const AUTHORS = [
  "Yang Tan", "Lingrong Zhang", "Mingchen Li", "Yuanxi Yu", "Bozitao Zhong", "Bingxin Zhou", "Nanqing Dong", "Liang Hong",
];

export function PlatformCitation({ lang }: { lang: "en" | "zh" }) {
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
