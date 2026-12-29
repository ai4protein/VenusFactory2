import { Navigate, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useLayoutEffect, useRef } from "react";
import "./manual-guide.css";
import { MANUAL_SECTIONS, langToManual, type ManualLanguage } from "../../lib/manualContent";
import { ModeLinkIcon } from "../../components/ChatModeIcon";
import { PageFooter } from "../../components/PageFooter";
import { useLang } from "../../lib/i18n";
import { useDocumentMeta } from "../../lib/useDocumentMeta";
import { canonicalManualPath } from "../../lib/manualCatalog";

export type ManualLayoutContext = {
  language: ManualLanguage;
};

const STRINGS = {
  en: {
    title: "User guide",
    subtitle: "From your first question to a reusable research result.",
    indexLabel: "Guide overview",
  },
  zh: {
    title: "手册",
    subtitle: "从第一次提问，到可复用的研究结果。",
    indexLabel: "手册目录",
  }
};

export function ManualLayout() {
  const { lang, t: translate } = useLang();
  const location = useLocation();
  const t = translate(STRINGS);
  useDocumentMeta({ title: `${t.title} — VenusFactory2`, description: t.subtitle });
  const language = langToManual(lang);

  const navigate = useNavigate();
  const guide = useRef<HTMLDivElement>(null);
  const zh = lang === 'zh';
  const chapters = [
    { path: 'index', label: t.indexLabel },
    ...MANUAL_SECTIONS.map(item => ({ path: item.key, label: item.title[lang] })),
  ];
  const groupHeadings: Record<string, string> = {
    agent: zh ? '对话与研究' : 'Chat & research',
    models: zh ? '模型与数据' : 'Models & data',
    library: zh ? '工作区' : 'Workspace',
  };
  useLayoutEffect(() => {
    if (!location.hash) guide.current?.closest('.vf2-main')?.scrollTo({ top: 0 });
  }, [location.pathname, location.hash]);

  const canonicalPath = canonicalManualPath(location.pathname, lang);
  if (canonicalPath && canonicalPath !== location.pathname) {
    return <Navigate to={`${canonicalPath}${location.search}${location.hash}`} replace />;
  }

  return (
    <div className="manual-v2-page" ref={guide}>
      <nav className="manual-chapters" aria-label={t.title}>
        <h2 className="vf-section-title"><ModeLinkIcon slug="researcher"/>{t.title}</h2>
        <div className="manual-v2-switcher">
          {chapters.map(tab => (
            <div key={tab.path}>
              {groupHeadings[tab.path] && <h3>{groupHeadings[tab.path]}</h3>}
              <NavLink
                to={`/${lang}/manual/${tab.path}`}
                end
                className={({ isActive }) => `manual-v2-switch-item ${isActive ? "active" : ""}`}
              >
                {tab.label}
              </NavLink>
            </div>
          ))}
        </div>
        <select aria-label={t.indexLabel} value={canonicalPath ? canonicalPath.split('/').at(-1) : ''}
          onChange={event => navigate(`/${lang}/manual/${event.target.value}`)}>
          {!canonicalPath && <option value="" disabled>{zh ? '选择章节' : 'Choose a guide'}</option>}
          {chapters.map(tab => <option key={tab.path} value={tab.path}>{tab.label}</option>)}
        </select>
      </nav>
      <div className="manual-reading">
        <Outlet key={location.pathname} context={{ language } satisfies ManualLayoutContext} />
        <PageFooter showNotice={false} />
      </div>
    </div>
  );
}
