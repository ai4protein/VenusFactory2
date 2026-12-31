import { useEffect, useMemo, useRef, useState } from "react";
import { useLang } from "../lib/i18n";
import sourcePapers from "./papers.json" with { type: "json" };
import { panelFor, profileTitle, referenceName, topicOf, typeLabel, type Example, type Profile } from "./collection";
import type { ProfileResponse } from "./profile.worker";
import { topicLabel } from "./topics";
import { ProfileResult } from "./ProfileResult";

type Props = { profile: Profile; entry: string; select: (value: string) => void };
type Session = "idle" | "pending" | "error" | number[];

function byGene(a: Example, b: Example) {
  return a.gene.localeCompare(b.gene, "en") || a.id.localeCompare(b.id, "en");
}

function Evidence({ model }: { model: Profile }) {
  const zh = useLang().lang === "zh";
  const { registry } = panelFor(model.id);
  const papers: Record<string, { journal: string; pfamListed: boolean }> = sourcePapers;
  const paper = papers[model.article];
  const count = model.citations.toLocaleString(zh ? "zh-CN" : "en-US");
  return <section className="pf-evidence">
    <h4>{zh ? "模型与证据来源" : "Model and evidence"}</h4>
    <div className="pf-references">
      <a href={`https://www.ebi.ac.uk/interpro/entry/pfam/${model.id}/`} target="_blank" rel="noreferrer">Pfam · {model.version}{"\u00a0"}↗</a>
      <a href={`https://www.ebi.ac.uk/interpro/entry/InterPro/${model.interpro}/`} target="_blank" rel="noreferrer">InterPro · {model.interpro}{"\u00a0"}↗</a>
      <a href={`/api/model-platform/profiles/${model.version}`} target="_blank" rel="noreferrer">
        {zh ? "登记信息" : "Registry record"} · JSON{"\u00a0"}↗
      </a>
    </div>
    <div className="pf-paper">
      <a href={`https://europepmc.org/article/MED/${model.article}`} target="_blank" rel="noreferrer">
        {paper.journal} · PMID {model.article}{"\u00a0"}↗
      </a>
      <span>{model.year} · {zh ? `被引 ${count} 次` : `${count} citations`}</span>
    </div>
    <p>{zh
      ? `相关论文收录于${paper.pfamListed ? " InterPro 和 Pfam" : " InterPro"}。被引数指论文在 Europe PMC 的引用次数（${registry.asOf}），不代表模型引用量。`
      : `This paper is listed by ${paper.pfamListed ? "InterPro and Pfam" : "InterPro"}. Europe PMC counts citations of the paper as of ${registry.asOf}. This is not a citation count for the profile.`}</p>
    <details>
      <summary>{zh ? "评分方法、版本和许可" : "Scoring, versions and licenses"}</summary>
      <p>{zh
        ? "每个条目有独立的 Pfam 参数，共用 HMMER Plan7 评分方法。计算单个局部匹配的 Viterbi 得分，扣除长度匹配的背景分，再换算为 bits。结果未经全库搜索校准，不适用 Pfam 收录阈值。"
        : "Each entry uses its own Pfam parameters and the same HMMER Plan7 scoring method. A single local Viterbi path is scored against a length-matched background and expressed in bits. Full-search calibration and Pfam gathering thresholds do not apply."}</p>
      <p>{zh ? "参考记录按结构注释选取。UniProt 未列出某个交叉引用时，不能据此认定该结构不存在。"
        : "The reference panel was selected by structural annotation. Missing cross-references do not establish absence."}</p>
      <div className="pf-references">
        <a target="_blank" rel="noreferrer" href="https://doi.org/10.1093/nar/gkaa913">{zh ? "Pfam 方法论文" : "Pfam publication"}{"\u00a0"}↗</a>
        <a target="_blank" rel="noreferrer" href="https://pfam-docs.readthedocs.io/en/latest/pfam.html">Pfam · CC0{"\u00a0"}↗</a>
        <a target="_blank" rel="noreferrer" href="https://www.uniprot.org/help/license">UniProt {registry.uniprot} · CC BY 4.0{"\u00a0"}↗</a>
        <a target="_blank" rel="noreferrer" href="https://github.com/EddyRivasLab/hmmer">HMMER{"\u00a0"}↗</a>
      </div>
      <p>{zh ? "条目元数据" : "Entry metadata"} · InterPro {registry.interpro}{zh
        ? "。模型版本以参数文件内的 Pfam 编号为准。"
        : ". The profile version comes from its Pfam accession inside the model file."}</p>
      <p>{zh ? "原始模型" : "Original profile"} · SHA-256 <code>{model.weightSha256}</code></p>
      <p>{zh ? "浏览器参数包" : "Browser bundle"} · SHA-256 <code>{registry.sha256}</code></p>
    </details>
  </section>;
}

export function ProfileInspector({ profile, entry, select }: Props) {
  const zh = useLang().lang === "zh";
  const [session, setSession] = useState<Session>("idle");
  const instance = useRef<Worker | null>(null);
  const timer = useRef<number | undefined>(undefined);
  const { registry, references: examples } = panelFor(profile.id);
  const example = examples.get(entry)!;
  const linked = profile.references.includes(entry);
  const groups = useMemo(() => [
    profile.references.map(k => examples.get(k)!).sort(byGene),
    registry.examples.filter(x => !profile.references.includes(x.id)).sort(byGene),
  ], [profile, registry, examples]);

  function stop() {
    window.clearTimeout(timer.current);
    instance.current?.terminate();
    instance.current = null;
  }
  useEffect(() => stop, []);

  function run() {
    stop();
    setSession("pending");
    try {
      const worker = new Worker(new URL("./profile.worker.ts", import.meta.url), { type: "module" });
      instance.current = worker;
      const finish = (next: Session) => {
        if (instance.current !== worker) return;
        stop();
        setSession(next);
      };
      worker.onerror = worker.onmessageerror = () => finish("error");
      worker.onmessage = ({ data }: MessageEvent<ProfileResponse>) => {
        const scores = data && typeof data === "object" && "scores" in data ? data.scores : undefined;
        const ok = data?.id === profile.id && Array.isArray(scores) && scores.length === examples.size
          && Array.from(scores).every(Number.isFinite);
        finish(ok ? scores : "error");
      };
      timer.current = window.setTimeout(() => finish("error"), 45_000);
      worker.postMessage(profile.id);
    } catch {
      stop();
      setSession("error");
    }
  }

  return <section aria-labelledby="pf-title">
    <div className="pf-identity">
      <p className="pf-accession"><code>{profile.version}</code><span>{profile.name}</span><span>{typeLabel(profile.kind, zh)}</span><span>{topicLabel(topicOf(profile), zh)}</span></p>
      <h3 id="pf-title">{profileTitle(profile, zh)}</h3>
      {zh && <p lang="en">{profile.label}</p>}
      <dl className="pf-stats">
        <div><dt>{zh ? "匹配位点" : "Match states"}</dt><dd>{profile.width}</dd></div>
        <div><dt>{zh ? "种子序列" : "Seed sequences"}</dt><dd>{profile.alignmentSize}</dd></div>
        <div><dt>{zh ? "交叉引用" : "Cross-references"}</dt><dd>{profile.references.length} / {examples.size}</dd></div>
      </dl>
    </div>
    <div className="pf-form">
      <label htmlFor="pf-example">{zh ? "人类参考蛋白" : "Human reference protein"}</label>
      <div className="pf-run">
        <select id="pf-example" value={entry} onChange={ev => select(ev.target.value)}>
          {groups.map((options, i) => <optgroup key={i} label={i
            ? (zh ? "其余参考记录" : "Other reference records")
            : (zh ? "列有此 Pfam 交叉引用" : "With this Pfam cross-reference")}>
            {options.map(ref => <option value={ref.id} key={ref.id}>{ref.gene} · {ref.id} · {ref.length} aa</option>)}
          </optgroup>)}
        </select>
        {session === "pending"
          ? <button className="pf-action" onClick={() => { stop(); setSession("idle"); }}>{zh ? "取消" : "Cancel"}</button>
          : <button className="pf-action" onClick={run}>{session === "error" ? (zh ? "重试" : "Retry")
            : Array.isArray(session) ? (zh ? "重新计算" : "Run again") : (zh ? "计算匹配得分" : "Score panel")}</button>}
      </div>
      <div className="pf-caption">
        <a href={`https://www.uniprot.org/uniprotkb/${entry}/entry`} target="_blank" rel="noreferrer">{referenceName(example)}{"\u00a0"}↗</a>
        <span>{linked
          ? (zh ? "UniProt 列有该 Pfam 交叉引用" : "Pfam cross-reference listed by UniProt")
          : (zh ? "UniProt 未列出该交叉引用" : "No cross-reference listed by UniProt")}</span>
      </div>
      {session === "idle" && <p>{zh ? `一次计算 ${examples.size} 条记录，可切换蛋白查看结果。首次加载约 ${(registry.bytes/1e6).toFixed(2)} MB。`
        : `One run scores all ${examples.size} records. Switch proteins to compare results. Initial download is ${(registry.bytes/1e6).toFixed(2)} MB.`}</p>}
      {session === "pending" && <p role="status">{zh ? "正在校验模型并计算得分…" : "Verifying the model and scoring the panel…"}</p>}
      {session === "error" && <p role="alert">{zh ? "未能加载、校验或运行该模型。请检查网络和安全连接后重试。"
        : "Could not load, verify or run the model. Check your network and secure connection, then retry."}</p>}
    </div>
    {Array.isArray(session) && <ProfileResult model={profile} entry={entry} scores={session}/>}
    <Evidence model={profile}/>
  </section>;
}
