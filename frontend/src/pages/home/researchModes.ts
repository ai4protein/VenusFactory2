import type { Lang } from "../../lib/i18n";

// The illustration and the three cards use the same destinations. A hosted
// installation can explain Scientist, but cannot start a local session.
export function researchModes(lang: Lang, scientistAvailable: boolean, draft: string) {
  const zh = lang === "zh";
  const chat = (mode: string) => "/agent/chat?" + new URLSearchParams({ mode, new: draft, entry: "home" });
  return [
    {
      id: "agent", name: "Agent", to: chat("agent"), localOnly: false,
      title: zh ? "查询与分析" : "Queries and analysis",
      lead: zh ? "查找蛋白质记录，比较不同数据库的注释，追问证据来源。"
        : "Find protein records, compare annotations across databases and trace a result to its source.",
      action: zh ? "开始对话" : "Start a chat",
    },
    {
      id: "scientist", name: "Scientist", localOnly: !scientistAvailable,
      to: chat("scientist"),
      title: zh ? "研究方案与评估" : "Methods and evaluation",
      lead: zh ? "比较每轮方案与对照结果，查看失败记录和修订依据。"
        : "Compare each proposal with a baseline and review failures and the reasoning behind revisions.",
      action: scientistAvailable ? (zh ? "开展研究" : "Start a study")
        : (zh ? "在 Agent 中了解" : "Ask Agent about setup"),
    },
    {
      id: "researcher", name: "Researcher", to: chat("researcher"), localOnly: false,
      title: zh ? "文献与报告" : "Literature and reports",
      lead: zh ? "按子课题整理文献和数据库证据，生成带引文和附件的研究报告。"
        : "Organize papers and database evidence by topic in a report with references and supporting files.",
      action: zh ? "整理文献" : "Review literature",
    },
  ] as const;
}

export type ResearchModes = ReturnType<typeof researchModes>;
