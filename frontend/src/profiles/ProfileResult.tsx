import { useMemo } from "react";
import { useLang } from "../lib/i18n";
import { panelFor, scoreFile, scoreSummary, type Profile } from "./collection";

function exportTable(model: Profile, scores: number[]) {
  const blob = new Blob([scoreFile(model, scores)], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = model.version + "-human-reference.csv";
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 30_000);
}

export function ProfileResult({ model, scores, entry }: { model: Profile; scores: number[]; entry: string }) {
  const zh = useLang().lang === "zh";
  const { registry } = panelFor(model.id);
  const target = registry.examples.findIndex(x => x.id === entry);
  const label = registry.examples[target].gene;
  const summary = useMemo(() => scoreSummary(scores, target, registry.examples.length), [scores, target, registry]);
  const { score, median, rank, ties, min, max, bins, active } = summary;
  const largest = Math.max(...bins);
  const marker = ((score - min) / (max - min || 1)) * 100;
  const format = (n: number) => n.toFixed(2);
  const unit = " bits";
  const count = scores.length;

  return <div className="pf-output">
    <div className="pf-output-head">
      <h4>{zh ? "匹配得分" : "Match scores"}</h4>
      <button className="pf-link" onClick={() => exportTable(model, scores)}>
        <svg aria-hidden="true" width="16" height="16" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.6">
          <path d="M10 2v11m-4-4 4 4 4-4M3 13v4h14v-4"/>
        </svg>
        {zh ? `下载 ${count} 条结果` : `Download ${count} scores`} · CSV
      </button>
    </div>
    <dl className="pf-scores" role="status">
      <div><dt>{label} · {entry}</dt><dd>{format(score)}<span>{unit}</span></dd></div>
      <div><dt>{zh ? "参考集中位数" : "Panel median"}</dt><dd>{format(median)}<span>{unit}</span></dd></div>
      <div><dt>{zh ? "参考集内排名" : "Rank in panel"}</dt><dd>{rank}<span> / {count}{ties > 1 && (zh ? " 并列" : " tied")}</span></dd></div>
    </dl>
    <figure className="pf-chart">
      <div className="pf-chart-label">
        <span>{zh ? "记录数" : "Records"}</span><span>{zh ? "当前记录" : "Selected record"} · {label}</span>
      </div>
      <div className="pf-histogram" role="img" aria-label={zh
        ? `${count} 条记录的匹配得分分布，范围 ${format(min)} 至 ${format(max)} bits。当前分组有 ${bins[active]} 条记录。`
        : `Distribution of ${count} records from ${format(min)} to ${format(max)} bits. The selected bin contains ${bins[active]} records.`}>
        <span className="pf-chart-max">{largest}</span><span className="pf-chart-zero">0</span>
        {bins.map((n, j) => <i key={j} className={j === active ? "pf-bin-current" : ""}
          style={{ height: n ? `${100*n/largest}%` : 0 }}
          title={`${format(min+(max-min)*j/bins.length)} – ${format(min+(max-min)*(j+1)/bins.length)} bits · ${n}`}/>)}
        <b style={{ left: `${marker}%` }}/>
      </div>
      <figcaption><span>{format(min)}</span><span>{zh ? "得分（bits）" : "Score (bits)"}</span><span>{format(max)}</span></figcaption>
    </figure>
    <p className="pf-interpret">{zh
      ? "得分衡量一条记录与当前模型的局部匹配程度。排名仅适用于这个参考集，不能作为功能或活性判定。"
      : "Higher scores indicate a closer local match to this profile. Ranks apply only to this panel and do not establish function or activity."}</p>
  </div>;
}
