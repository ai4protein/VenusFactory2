import { useLang } from "../lib/i18n";
import { ModeLinkIcon } from "./ChatModeIcon";
import { LangLink } from "./LangLink";
import { LanguageSwitch } from "./LanguageSwitch";

export function WorkspaceNav({ path }: { path: string }) {
  const zh = useLang().lang === "zh";
  const projects = /^\/models\/rsi(?:\/|$)/.test(path);
  return <header className="workspace-nav">
    <nav aria-label={zh ? "工作台导航" : "Workspace navigation"}>
      <LangLink to="/agent/chat" aria-current={path === "/agent/chat" ? "page" : undefined}>
        <ModeLinkIcon slug="agent" />{zh ? "对话" : "Chat"}
      </LangLink>
      <LangLink to="/models" aria-current={path.startsWith("/models") && !projects ? "location" : undefined}>
        <span className="workspace-long">{zh ? "模型广场" : "Model Plaza"}</span>
        <span className="workspace-short">{zh ? "模型" : "Models"}</span>
      </LangLink>
      <LangLink className="workspace-projects" to="/models/rsi" aria-current={projects ? "location" : undefined}>
        <span className="workspace-long">{zh ? "研究项目" : "Research projects"}</span>
        <span className="workspace-short">{zh ? "项目" : "Projects"}</span>
      </LangLink>
      <LangLink className="workspace-extras" to="/databases" aria-current={/^\/databases\/?$/.test(path) ? "page" : undefined}>{zh ? "数据库" : "Databases"}</LangLink>
      <LangLink className="workspace-extras" to="/manual/index" aria-current={path.startsWith("/manual") ? "location" : undefined}>
        {zh ? "使用手册" : "Manual"}
      </LangLink>
    </nav>
    <LanguageSwitch />
  </header>;
}
