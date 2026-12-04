import { useEffect, useState } from "react";
import { MolstarViewer } from "./MolstarViewer";
import { fileUrlFor } from "../lib/richContent";
import { renderMarkdown } from "../lib/markdown";
import { parseDelimitedTable, type DelimitedTable } from "../lib/delimitedTable";
import { useLang } from "../lib/i18n";

/**
 * Modal that previews a session file inline. Picks renderer by extension:
 *   - pdb/cif/mmcif/ent → MolstarViewer (3D)
 *   - png/jpg/svg/gif/webp/bmp/tiff → <img>
 *   - html/htm → sandboxed <iframe>
 *   - csv/tsv → parsed table
 *   - fasta family → monospace text (chunked + colorized residues optional)
 *   - md → rendered markdown (with hljs / table scroll wrapper)
 *   - txt/json/yaml/log → fenced code block; other types remain downloadable.
 */
export interface PreviewableFile {
  name: string;
  abs: string;
  url?: string;
  size: number;
  ext: string;
}

const IMAGE_EXTS = new Set(["png", "jpg", "jpeg", "gif", "webp", "bmp", "svg", "tiff", "tif"]);
// Anything Molstar can render — PDB/CIF for biomolecules, MOL/SDF/MOL2 for
// small molecules / ligands.
const STRUCT_EXTS = new Set(["pdb", "cif", "mmcif", "ent", "mol", "sdf", "mol2"]);
const HTML_EXTS = new Set(["html", "htm"]);
const CSV_EXTS = new Set(["csv", "tsv"]);
const FASTA_EXTS = new Set(["fasta", "fa", "faa", "fna", "ffn", "frn"]);
const MD_EXTS = new Set(["md", "markdown"]);
const TEXT_EXTS = new Set([
  "txt", "json", "yaml", "yml", "log", "py", "sh", "js", "ts", "tsx", "jsx",
  "css", "html", "xml", "sql", "r",
]);

function fmtSize(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

function CsvView({ url, sep }: { url: string; sep: "," | "\t" }) {
  const zh = useLang().lang === "zh";
  const [data, setData] = useState<DelimitedTable | null>(null);
  const [err, setErr] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    setData(null); setErr(false);
    fetch(url, { signal: controller.signal })
      .then((r) => (r.ok ? r.text() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then((text) => {
        if (!controller.signal.aborted) setData(parseDelimitedTable(text, sep, { maxRows: 200, maxChars: 1_000_000 }));
      })
      .catch(() => { if (!controller.signal.aborted) setErr(true); });
    return () => controller.abort();
  }, [url, sep]);
  if (err) return <div className="fpm-error">{zh ? "无法预览此表格，可下载查看。" : "Table preview unavailable. Download to view the file."}</div>;
  if (!data) return <div className="fpm-loading">{zh ? "正在加载…" : "Loading…"}</div>;
  if (!data.headers.length) return <div className="fpm-loading">{data.truncated
    ? (zh ? "请下载查看完整表格。" : "Download to view the complete table.")
    : (zh ? "表格为空。" : "This table is empty.")}</div>;
  return (
    <div className="fpm-csv">
      <table>
        <thead>
          <tr>{data.headers.map((h, i) => <th key={i}>{h}</th>)}</tr>
        </thead>
        <tbody>
          {data.rows.map((row, i) => (
            <tr key={i}>
              {row.map((cell, j) => <td key={j}>{cell}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
      {data.truncated && <div className="fpm-csv-truncated">{zh
        ? `显示前 ${data.rows.length} 行，下载可查看完整表格。`
        : `Showing the first ${data.rows.length} rows. Download for the complete table.`}</div>}
    </div>
  );
}

function TextPreview({ url, markdown = false, lang = "" }: { url: string; markdown?: boolean; lang?: string }) {
  const zh = useLang().lang === "zh";
  const [text, setText] = useState<string | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    fetch(url, { signal: controller.signal })
      .then(response => {
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        return response.text();
      })
      .then(value => {
        if (!controller.signal.aborted) setText(markdown ? value : value.slice(0, 2_000_000));
      })
      .catch(reason => { if (!controller.signal.aborted) setError(String(reason)); });
    return () => controller.abort();
  }, [url, markdown]);

  if (error) return <div className="fpm-error" role="alert">{error}</div>;
  if (text === null) return <div className="fpm-loading" role="status">{zh ? "加载中…" : "Loading…"}</div>;
  if (text === "") return <div className="fpm-loading">{zh ? "文件为空。" : "This file is empty."}</div>;
  let source = text;
  if (!markdown) {
    // A literal fence in a log or source file must remain part of the code block.
    let length = 3;
    for (const match of text.matchAll(/`{3,}/g)) length = Math.max(length, match[0].length + 1);
    const fence = "`".repeat(length);
    source = fence + lang + "\n" + text + "\n" + fence;
  }
  return <div className={markdown ? "fpm-md chat-msg-body" : "fpm-text chat-msg-body"}
    dangerouslySetInnerHTML={{ __html: renderMarkdown(source) }} />;
}

function PdfPreview({ url, name }: { url: string; name: string }) {
  const zh = useLang().lang === "zh";
  const [source, setSource] = useState(""), [failed, setFailed] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    let objectUrl: string | undefined;
    void fetch(url, { signal: controller.signal })
      .then(response => {
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        return response.blob();
      })
      .then(blob => {
        if (controller.signal.aborted) return;
        // The original upload may have a generic or unrelated MIME type.
        objectUrl = URL.createObjectURL(blob.slice(0, blob.size, "application/pdf"));
        setSource(objectUrl);
      })
      .catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => {
      controller.abort();
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [url]);
  if (failed) return <div className="fpm-error" role="alert">{zh ? "无法预览 PDF，可下载查看。" : "PDF preview unavailable. Download to view the file."}</div>;
  if (!source) return <div className="fpm-loading" role="status">{zh ? "加载中…" : "Loading…"}</div>;
  return <iframe className="fpm-iframe" src={source} title={name} referrerPolicy="no-referrer"/>;
}

export function FilePreviewModal({
  file,
  onClose,
}: {
  file: PreviewableFile | null;
  onClose: () => void;
}) {
  const zh = useLang().lang === "zh";
  const downloadLabel = zh ? "下载原文件" : "Download original file";
  // Close on Escape.
  useEffect(() => {
    if (!file) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [file, onClose]);

  if (!file) return null;
  const ext = (file.ext || "").toLowerCase();
  const url = file.url || fileUrlFor(file.abs);

  let body: React.ReactNode;
  if (STRUCT_EXTS.has(ext)) {
    body = (
      <div className="fpm-molstar-wrap">
        <MolstarViewer filePath={file.abs} sourceUrl={url} format={file.ext} label={file.name} />
      </div>
    );
  } else if (IMAGE_EXTS.has(ext)) {
    body = (
      <div className="fpm-image-wrap">
        <img src={url} alt={file.name} />
      </div>
    );
  } else if (ext === "pdf") {
    body = <PdfPreview key={url} url={url} name={file.name}/>;
  } else if (HTML_EXTS.has(ext)) {
    body = (
      <iframe
        className="fpm-iframe"
        src={url}
        title={file.name}
        sandbox=""
        referrerPolicy="no-referrer"
      />
    );
  } else if (CSV_EXTS.has(ext)) {
    body = <CsvView key={url} url={url} sep={ext === "tsv" ? "\t" : ","} />;
  } else if (MD_EXTS.has(ext)) {
    body = <TextPreview key={url} url={url} markdown />;
  } else if (FASTA_EXTS.has(ext)) {
    body = <TextPreview key={url} url={url} lang="" />;
  } else if (TEXT_EXTS.has(ext)) {
    body = <TextPreview key={url} url={url} lang={ext === "py" ? "python" : ext} />;
  } else {
    body = (
      <div className="fpm-unknown">
        <p>{zh ? "此文件类型暂不支持预览。" : "Preview unavailable for this file type."}</p>
      </div>
    );
  }

  return (
    <div className="fpm-backdrop" onClick={onClose}>
      <div className="fpm-modal" onClick={(e) => e.stopPropagation()}>
        <header className="fpm-head">
          <span className="fpm-name" title={file.name}>{file.name}</span>
          <span className="fpm-meta">
            <span>{fmtSize(file.size)}</span>
            <span>·</span>
            <span>.{ext}</span>
          </span>
          <a
            className="fpm-open"
            href={url}
            download={file.name}
            aria-label={downloadLabel}
            title={downloadLabel}
          >
            <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"/>
            </svg>
          </a>
          <button
            type="button"
            className="fpm-close"
            onClick={onClose}
            aria-label={zh ? "关闭" : "Close"}
          >✕</button>
        </header>
        <div className="fpm-body">{body}</div>
      </div>
    </div>
  );
}
