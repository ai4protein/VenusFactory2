import { useEffect, useMemo, useRef, useState } from "react";
import { ModalDialog } from "../../components/ModalDialog";
import { Link, useOutletContext, useParams } from "react-router-dom";
import {
  getManualSection,
  loadManualMarkdown,
  renderManualHtml,
  type TocItem
} from "../../lib/manualContent";
import { manualChatHref } from "../../lib/manualCatalog";
import type { ManualLayoutContext } from "./ManualLayout";
import { useLang } from "../../lib/i18n";

const STRINGS = {
  en: {
    notFoundTitle: "Manual section not found",
    notFoundBody: "Choose a chapter in the user guide.",
    loadingOutline: "Loading outline...",
    noHeadings: "No headings found.",
    imageAlt: "Manual image",
    closeImage: "Close image",
    imageMissing: "Image unavailable."
  },
  zh: {
    notFoundTitle: "未找到手册章节",
    notFoundBody: "请从手册目录选择章节。",
    loadingOutline: "目录加载中…",
    noHeadings: "未找到标题。",
    imageAlt: "手册图片",
    closeImage: "关闭图片",
    imageMissing: "图片暂不可用。"
  }
};

function buildNotFoundHtml(title: string, body: string) {
  return `<h1>${title}</h1><p>${body}</p>`;
}

export function ManualDocPage() {
  const { section: sectionParam } = useParams<{ section: string }>();
  const section = useMemo(() => getManualSection(sectionParam), [sectionParam]);
  const { language } = useOutletContext<ManualLayoutContext>();
  const t = useLang().t(STRINGS);

  const [loading, setLoading] = useState(true);
  const [toc, setToc] = useState<TocItem[]>([]);
  const [html, setHtml] = useState("");
  const [activeId, setActiveId] = useState("");
  const [modalImage, setModalImage] = useState<{ src: string; alt: string } | null>(null);
  const contentRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    let alive = true;
    async function run() {
      setLoading(true);
      setActiveId("");
      if (!section) {
        setToc([]);
        setHtml(buildNotFoundHtml(t.notFoundTitle, t.notFoundBody));
        setLoading(false);
        return;
      }
      const markdown = await loadManualMarkdown(section.key, language);
      if (!alive) return;
      const rendered = renderManualHtml(markdown, language);
      setToc(rendered.toc);
      setHtml(rendered.html);
      setLoading(false);
    }
    void run();
    return () => {
      alive = false;
    };
  }, [language, section, t]);

  useEffect(() => {
    if (!contentRef.current) return;
    const root = contentRef.current;

    // The same table may fit on a desktop and scroll in a narrow reading pane.
    const tables = Array.from(root.querySelectorAll<HTMLElement>('table, pre'));
    const updateOverflow = () => {
      for (const el of tables) {
        if (el.scrollWidth > el.clientWidth) el.tabIndex = 0;
        else el.removeAttribute('tabindex');
      }
    };
    updateOverflow();
    const observer = new ResizeObserver(updateOverflow);
    for (const el of tables) observer.observe(el);

    const handleImageClick = (event: Event) => {
      const target = event.target as HTMLElement | null;
      if (!target || target.tagName.toLowerCase() !== "img" || target.closest("a")) return;
      const image = target as HTMLImageElement;
      setModalImage({ src: image.src, alt: image.alt || t.imageAlt });
    };
    root.addEventListener("click", handleImageClick);

    const activateImage = (event: KeyboardEvent) => {
      if (!(event.target instanceof HTMLImageElement) || event.target.closest("a")) return;
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        event.target.click();
      }
    };
    root.addEventListener("keydown", activateImage);
    const images = Array.from(root.querySelectorAll("img"));
    const restoreFns: Array<() => void> = [];
    for (const image of images) {
      if (!image.closest("a")) {
        image.tabIndex = 0;
        image.setAttribute("role", "button");
        image.setAttribute("aria-label", image.alt || t.imageAlt);
        image.setAttribute("aria-haspopup", "dialog");
      }
      const onError = () => {
        const holder = document.createElement("div");
        holder.className = "manual-v2-image-error";
        holder.textContent = t.imageMissing;
        image.replaceWith(holder);
      };
      image.addEventListener("error", onError, { once: true });
      restoreFns.push(() => image.removeEventListener("error", onError));
    }

    return () => {
      observer.disconnect();
      root.removeEventListener("keydown", activateImage);
      root.removeEventListener("click", handleImageClick);
      for (const fn of restoreFns) fn();
    };
  }, [html]);

  useEffect(() => {
    function syncActiveHeading() {
      if (!contentRef.current || toc.length === 0) return;
      const topOffset = 140;
      let currentId = toc[0].id;
      for (const item of toc) {
        const anchor = contentRef.current.querySelector(`#${item.id}`);
        if (!anchor) continue;
        const top = anchor.getBoundingClientRect().top;
        if (top <= topOffset) {
          currentId = item.id;
        } else {
          break;
        }
      }
      setActiveId(currentId);
    }

    // The browser's initial fragment navigation precedes the Markdown fetch.
    const target = toc.find(item => item.id === window.location.hash.slice(1));
    if (target) contentRef.current?.querySelector(`#${target.id}`)?.scrollIntoView();

    syncActiveHeading();
    // Scroll events from the desktop content pane do not bubble to window.
    const pane = contentRef.current?.closest(".vf2-main");
    pane?.addEventListener("scroll", syncActiveHeading, { passive: true });
    window.addEventListener("scroll", syncActiveHeading, { passive: true });
    return () => {
      pane?.removeEventListener("scroll", syncActiveHeading);
      window.removeEventListener("scroll", syncActiveHeading);
    };
  }, [toc, html]);

  return (
    <section className="manual-v2-panel">
      <aside className="manual-v2-nav">
        {loading ? (
          <p>{t.loadingOutline}</p>
        ) : toc.length === 0 ? (
          <p>{t.noHeadings}</p>
        ) : (
          <ul>
            {toc.map((item) => (
              <li key={item.id}>
                <a
                  href={`#${item.id}`}
                  aria-current={activeId === item.id ? "location" : undefined}
                  className={`manual-v2-nav-link level-${item.level} ${activeId === item.id ? "active" : ""}`}
                >
                  {item.title}
                </a>
              </li>
            ))}
          </ul>
        )}
      </aside>

      <div className="manual-v2-content-wrap">
        {section && <div className="manual-guide-actions"><Link to={manualChatHref(section.key, language === 'Chinese' ? 'zh' : 'en')} className="manual-guide-ask">{language === 'Chinese' ? '询问 Agent' : 'Ask Agent'} <span aria-hidden="true">↗</span></Link></div>}
        <article
          ref={contentRef}
          className="manual-v2-content manual-v2-markdown"
          dangerouslySetInnerHTML={{ __html: html }}
        />
      </div>

      {modalImage && (
        <ModalDialog className="manual-v2-image-modal" label={modalImage.alt} onDismiss={() => setModalImage(null)}>
          <button type="button" aria-label={t.closeImage} onClick={() => setModalImage(null)}>×</button>
          <img src={modalImage.src} alt={modalImage.alt} />
        </ModalDialog>
      )}
    </section>
  );
}
