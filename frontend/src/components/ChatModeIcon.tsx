import { CHAT_MODE_LABELS, type WorkspaceChatMode } from "../lib/unifiedChatHistory";

const routes: Partial<Record<string, WorkspaceChatMode>> = {
  agent: "science_agent", scientist: "science_expert", researcher: "researcher",
};

export function ModeLinkIcon({ slug }: { slug: string }) {
  const mode = routes[slug];
  return mode ? <ChatModeIcon mode={mode} decorative /> : null;
}

type Props = { mode: WorkspaceChatMode; decorative?: boolean };

// A common 16-pixel grid keeps each symbol legible in history and at display size.
export function ChatModeIcon({ mode, decorative = false }: Props) {
  return <svg className="chat-mode-icon" viewBox="0 0 16 16" width="16" height="16" shapeRendering="crispEdges"
    role={decorative ? undefined : "img"} aria-hidden={decorative || undefined}
    aria-label={decorative ? undefined : CHAT_MODE_LABELS[mode]}>
    <g stroke="none" fill="#1b2e55">
      {mode === "science_agent" ? <>
        <path d="M7 0h2v3H7zM2 3h12v2h1v2h1v4h-1v1h-1v1H8v1H6v1H4v-2H2v-1H1v-1H0V7h1V5h1z" />
        <path fill="#7ae4c3" d="M3 4h10v1h1v6h-1v1H7v1H5v-1H3v-1H2V5h1z" />
        <path fill="#eefaff" d="M3 4h10v1H3zM2 5h1v5H2z" />
        <path d="M4 6h8v4H4z" />
        <path fill="white" d="M6 7h1v2H6zM9 7h1v2H9z" />
        <path fill="#f2ad32" d="M7 0h2v2H7z" />
      </> : mode === "science_expert" ? <>
        <path d="M5 1h6v2h-1v4h1v1h1v2h1v1h1v2h1v2H1v-2h1v-2h1v-1h1V8h1V7h1V3H5z" />
        <path fill="#f4fcff" d="M7 3h2v5h1v1h1v2h1v1h1v2H3v-2h1v-1h1V9h1V8h1z" />
        <path fill="#4588ef" d="M5 10h3V9h3v2h1v1h1v2H3v-2h1v-1h1z" />
        <path fill="#9ee7ff" d="M4 11h8v1H4zM5 12h1v1H5zM9 13h1v1H9z" />
        <path fill="#2778e8" d="M1 4h2v2H1zM12 5h1v1h-1zM13 1h2v2h-2z" />
      </> : <>
        <path d="M1 2h6v1h2V2h6v1h1v11h-6v1H6v-1H0V3h1z" />
        <path fill="#fcc357" d="M1 3h5v1h1v9H6v-1H1zM9 4h1V3h5v9h-5v1H9z" />
        <path fill="#fff9d5" d="M2 3h4v1h1v7H6v-1H2zM9 4h1V3h4v7h-4v1H9z" />
        <path fill="#bf8d41" d="M3 5h3v1H3zM3 7h3v1H3zM10 7h3v1h-3z" />
        <path fill="#f36d5d" d="M11 2h2v4h-1V5h-1z" />
      </>}
    </g>
  </svg>;
}
