import { SidebarIcon } from "./SidebarIcon";
import { NewChatButton } from "./NewChatButton";
import { warmPage } from "../lib/pageLoaders";
import { openQuota } from "../lib/onlineQuota";
import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { useLocation } from "react-router-dom";
import { LangNavLink } from "./LangLink";
import { LanguageSwitch } from "./LanguageSwitch";
import { LOGO_VENUS_URL } from "../lib/brandAssets";
import { useLang } from "../lib/i18n";

export const SidebarContext = createContext<{ target: HTMLElement | null; closeOnNarrow: () => void }>({ target: null, closeOnNarrow: () => {} });
export function SidebarContent({ children }: { children: ReactNode }) {
  const { target } = useContext(SidebarContext);
  return target ? createPortal(children, target) : null;
}
export function useSidebar() { return useContext(SidebarContext); }

export function AppSidebar({ collapsed, toggle, mode, historyRef, onNavigate }: {
  collapsed: boolean; toggle: () => void; mode: "unknown" | "local" | "online";
  historyRef: (node: HTMLDivElement | null) => void; onNavigate: () => void;
}) {
  const { lang } = useLang();
  const zh = lang === "zh";
  const label = (en: string, cn: string) => zh ? cn : en;
  const location = useLocation();
  const deploymentLabel = mode === "local" ? label("Local", "本地") : mode === "online" ? label("Online", "在线") : "";
  const modelsLabel = label("Model Plaza", "模型广场");
  const libraryLabel = mode === "online" ? label("Library · Unavailable online", "文件库 · 在线模式不可用") : label("Library", "文件库");
  const manualLabel = label("Manual", "使用手册");
  const [settingsOpen, setSettingsOpen] = useState(false);
  const settingsRoot = useRef<HTMLElement>(null);
  const settingsButton = useRef<HTMLButtonElement>(null);
  const settingsPanel = useRef<HTMLDivElement>(null);
  const route = location.pathname.replace(/^\/(en|zh)(?=\/|$)/, "");
  useEffect(() => { setSettingsOpen(false); }, [route, location.search, collapsed]);
  useEffect(() => {
    if (!settingsOpen) return;
    settingsPanel.current?.querySelector<HTMLButtonElement>("button:not(:disabled)")?.focus();
    const outside = (event: PointerEvent) => {
      if (!settingsRoot.current?.contains(event.target as Node)) setSettingsOpen(false);
    };
    const escape = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      event.stopPropagation(); setSettingsOpen(false); settingsButton.current?.focus();
    };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", escape, true);
    return () => { document.removeEventListener("pointerdown", outside); document.removeEventListener("keydown", escape, true); };
  }, [settingsOpen]);
  function navigateFromSettings() { setSettingsOpen(false); onNavigate(); }
  return <aside className={`vf2-sidebar app-sidebar${collapsed ? " collapsed" : ""}`} aria-label={label("Sidebar", "侧栏")}>
    <div className="app-sidebar-top">
      <LangNavLink to="/" end className="app-sidebar-brand" title="VenusFactory2" aria-label="VenusFactory2">
        <img src={LOGO_VENUS_URL} width={28} height={28} alt=""/><span>VenusFactory<sup>2</sup></span>
      </LangNavLink>
      <button type="button" className="app-sidebar-toggle" onClick={toggle} aria-expanded={!collapsed}
        title={label(collapsed ? "Expand sidebar" : "Collapse sidebar", collapsed ? "展开侧栏" : "收起侧栏")}
        aria-label={label(collapsed ? "Expand sidebar" : "Collapse sidebar", collapsed ? "展开侧栏" : "收起侧栏")}><SidebarIcon name="panel"/></button>
    </div>
    <nav className="app-sidebar-primary" aria-label={label("Main navigation", "主导航")}>
      <NewChatButton lang={lang} onNavigate={onNavigate}/>
      <LangNavLink to="/models" onPointerEnter={() => warmPage("ModelPlazaPage")} onFocus={() => warmPage("ModelPlazaPage")} onClick={onNavigate} title={modelsLabel} aria-label={modelsLabel}
        className={({ isActive }) => `app-sidebar-link${isActive ? " active" : ""}`}>
        <SidebarIcon name="models"/><span>{modelsLabel}</span>
      </LangNavLink>
      <LangNavLink to="/databases" onClick={onNavigate} title={label("Databases", "数据库")} aria-label={label("Databases", "数据库")}
        className={({ isActive }) => `app-sidebar-link${isActive ? " active" : ""}`}>
        <SidebarIcon name="databases"/><span>{label("Databases", "数据库")}</span>
      </LangNavLink>
      <LangNavLink to="/library" onClick={onNavigate} title={libraryLabel} aria-label={collapsed ? libraryLabel : undefined}
        className={({ isActive }) => `app-sidebar-link${isActive ? " active" : ""}`}>
        <SidebarIcon name="library"/><span>{label("Library", "文件库")}</span>
        {mode === "online" && <small>{label("Local only", "仅本地")}</small>}
      </LangNavLink>
      <LangNavLink to="/manual" onClick={onNavigate} title={manualLabel} aria-label={collapsed ? manualLabel : undefined}
        className={({ isActive }) => `app-sidebar-link${isActive ? " active" : ""}`}>
        <SidebarIcon name="manual"/><span>{manualLabel}</span>
      </LangNavLink>
    </nav>
    <div className="app-sidebar-history" ref={historyRef}/>
    <footer className="app-sidebar-footer" ref={settingsRoot}
      onBlur={event => { if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget as Node)) setSettingsOpen(false); }}>
      {settingsOpen && <div className="sidebar-settings-menu" id="sidebar-settings-menu" ref={settingsPanel}
        role="dialog" aria-label={label("Settings", "设置")}>
        <div className="sidebar-settings-language">
          <SidebarIcon name="language"/><span>{label("Language", "语言")}</span><LanguageSwitch variant="compact"/>
        </div>
        <div className="sidebar-settings-divider"/>
        {mode === "online" && <button type="button" className="sidebar-settings-item" onClick={() => { navigateFromSettings(); openQuota(); }}><SidebarIcon name="chat"/><span>{label("Extra allowance (Feedback)", "额外额度（反馈）")}</span></button>}
        {mode === "local" && <>
          <LangNavLink to="/admin" className="sidebar-settings-item" onClick={navigateFromSettings}><SidebarIcon name="settings"/><span>{label("Administration", "管理后台")}</span></LangNavLink>
        </>}
      </div>}
      <button ref={settingsButton} type="button" className={`app-sidebar-link${settingsOpen ? " active" : ""}`}
        onClick={() => setSettingsOpen(open => !open)} title={label("Settings", "设置")}
        aria-label={collapsed ? [label("Settings", "设置"), deploymentLabel].filter(Boolean).join(" ") : undefined}
        aria-haspopup="dialog" aria-expanded={settingsOpen} aria-controls={settingsOpen ? "sidebar-settings-menu" : undefined}>
        <SidebarIcon name="settings"/><span>{label("Settings", "设置")}</span>
        {deploymentLabel && <>{" "}<small>{deploymentLabel}</small></>}
      </button>
    </footer>
  </aside>;
}
