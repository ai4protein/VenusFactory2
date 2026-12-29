import { ModeLinkIcon } from "../../components/ChatModeIcon";
import { LangLink } from "../../components/LangLink";
import type { Lang } from "../../lib/i18n";
import { Arrow } from "./Arrow";
import { illustrations } from "./proteinViews";
import type { ResearchModes } from "./researchModes";
import { useProteinView } from "./useProteinView";
import "./ProteinViewer.css";

const posters = {
  "1GFL": new URL("../../assets/poster-1GFL.png", import.meta.url).href,
  "1MBN": new URL("../../assets/poster-1MBN.png", import.meta.url).href,
  "1UBQ": new URL("../../assets/poster-1UBQ.png", import.meta.url).href,
  "4HHB": new URL("../../assets/poster-4HHB.png", import.meta.url).href,
  "1CRN": new URL("../../assets/poster-1CRN.png", import.meta.url).href,
};

function Paths() {
  const paths = [
    ["#287898", "M174 63 C222 63 240 126 289 126", "M289 126 C321 126 335 133 381 133", "M287 121l7 5-7 5"],
    ["#b17615", "M174 184 H262", "M262 184 H381", "M260 179l7 5-7 5"],
    ["#6866ba", "M174 305 C222 305 240 242 289 242", "M289 242 C321 242 335 235 381 235", "M287 237l7 5-7 5"],
  ];
  return <svg className="fold-links" aria-hidden="true" viewBox="0 0 640 368" fill="none">
    {paths.map(([color, line, tail, tip], n) => <g key={color} stroke={color}>
      <path d={line} strokeWidth="1.6" opacity=".5" />
      <path d={line} transform="translate(0 7)" opacity=".16" />
      <path d={line} transform="translate(0 -7)" opacity=".16" />
      <path d={tail} opacity=".3" />
      <path className="fold-flow" pathLength={150} d={line} strokeWidth="3.3" strokeDasharray="10 160"
        style={{ animationDelay: `${-0.45 - 0.77 * n}s` }} />
      <path d={tip} fill={color} stroke="none" />
    </g>)}
  </svg>;
}

function Chevron({ back = false }: { back?: boolean }) {
  return <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor"
    strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d={back ? "M10 3L5 8l5 5" : "M6 3l5 5-5 5"} />
  </svg>;
}

export function ProteinViewer({ lang, modes }: { lang: Lang; modes: ResearchModes }) {
  const zh = lang === "zh";
  const view = useProteinView();
  const { slide, index, choose, unavailable, ready } = view;
  const name = slide[lang];
  const chain = zh ? `${slide.chains} 链` : `${slide.chains.length > 1 ? "Chains" : "Chain"} ${slide.chains}`;
  const caption = `${name} · PDB ${slide.id} · ${chain}`;
  const reset = zh ? "重置视角" : "Reset view";
  const toggle = view.playing ? (zh ? "暂停旋转和切换" : "Pause rotation and slideshow")
    : (zh ? "播放旋转和切换" : "Play rotation and slideshow");

  return <figure className="fold" ref={view.box} aria-label={zh ? "蛋白质结构示意图" : "Protein illustrations"}
    data-moving={view.running}>
    <div className="fold-scene">
      <nav aria-label={zh ? "按模式进入对话" : "Start a conversation by mode"}>
        {modes.map(mode => {
          const label = `${mode.name} · ${mode.title}${mode.localOnly ? (zh ? "，在 Agent 中了解本地模式" : ", ask Agent about local setup") : ""}`;
          return <LangLink className="fold-mode" data-mode={mode.id} data-entry="icon" key={mode.id} to={mode.to} title={label} aria-label={label}>
            <span>{mode.name}<Chevron /></span><ModeLinkIcon slug={mode.id} />
          </LangLink>;
        })}
      </nav>
      <Paths />
      <div className="fold-view">
        {!ready && <img src={posters[slide.id]} width={158} height={154} alt={unavailable ? caption : ""} />}
        <canvas ref={view.canvas} width={158} height={154} role="img" tabIndex={unavailable ? -1 : 0}
          aria-hidden={unavailable || undefined} aria-label={caption} aria-describedby="fold-help"
          title={zh ? "按住拖动可旋转" : "Drag to rotate"} {...view.handlers} />
      </div>
      <span className="fold-help" id="fold-help">{zh
        ? "基于 Cα 坐标的像素示意图。拖动或使用方向键旋转，按 Home 重置。"
        : "Pixel illustration from Cα positions. Drag or use arrow keys to rotate. Press Home to reset."}</span>
      {!unavailable && <button className="fold-reset" type="button" onClick={() => choose(index)} aria-label={reset} title={reset}>
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
          <path d="M4 4v6h6M4.8 9a8 8 0 1 1 0 6" />
        </svg>
      </button>}
    </div>
    <figcaption>
      <div className="fold-caption" aria-live={view.playing ? "off" : "polite"} aria-atomic="true">
        <strong>{name}</strong>
        <a href={`https://www.rcsb.org/structure/${slide.id}`} rel="noopener noreferrer" target="_blank"
          onFocus={() => view.setPlaying(false)} onPointerEnter={() => view.setReading(true)}
          onPointerLeave={() => view.setReading(false)} title={caption}>
          PDB {slide.id}{slide.id === "1GFL" && " · " + chain}<Arrow diagonal />
        </a>
        <span title={zh ? "X 射线衍射分辨率" : "X-ray resolution"}>{slide.resolution} Å</span>
      </div>
      <div className="fold-controls">
        <button type="button" onClick={() => choose(index - 1)} aria-label={zh ? "上一个蛋白质" : "Previous protein"}><Chevron back /></button>
        <div className="fold-thumbs" role="group" aria-label={zh ? "选择蛋白质" : "Choose a protein"}>
          {illustrations.map((entry, i) => <button type="button" key={entry.id} aria-pressed={i === index}
            title={entry[lang] + " · " + entry.id} aria-label={entry[lang] + " · " + entry.id} onClick={() => choose(i)}>
            <img src={posters[entry.id]} width={38} height={35} alt="" />
          </button>)}
        </div>
        <button type="button" onClick={() => choose(index + 1)} aria-label={zh ? "下一个蛋白质" : "Next protein"}><Chevron /></button>
        {!unavailable && <button type="button" className="fold-play" onClick={() => view.setPlaying(v => !v)}
          aria-label={toggle} title={toggle}>
          <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">
            <path d={view.playing ? "M4 3h3v10H4zM9 3h3v10H9z" : "M4 2l9 6-9 6z"} />
          </svg>
        </button>}
      </div>
    </figcaption>
  </figure>;
}
