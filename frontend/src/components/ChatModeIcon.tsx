import { CHAT_MODE_LABELS, type WorkspaceChatMode } from "../lib/unifiedChatHistory";

const routes: Partial<Record<string, WorkspaceChatMode>> = {
  agent: "science_agent", scientist: "science_expert", researcher: "researcher",
};

// Shared 16-unit silhouettes. Small controls inherit text colour, while the
// landing page and empty states add tinted fills at integral pixel scales.
function ModeGlyph({ mode, illustrated }: { mode: WorkspaceChatMode; illustrated: boolean }) {
  switch (mode) {
    case "science_agent":
      return <>
        <path fillRule="evenodd" d="M7 0h2v2H9v1h4v1h1v1h1v7h-1v1H8v1H6v1H4v-2H2v-1H1V5h1V4h1V3h4ZM3 4v1H2v7h3v2h1v-1h2v-1h6V5h-1V4Z" />
        {illustrated && <>
          <path fill="#bde8dd" d="M3 4h10v1h1v7H8v1H6v1H5v-2H2V5h1Z" />
          <path fill="#70b9ab" d="M13 6h1v6H8v1H6v1H5v-2H3v-1h10Z" />
          <path fill="#fff" d="M3 5h5v1H4v2H3Z" />
          <path fill="#e5a43b" d="M7 0h2v2H7Z" />
        </>}
        <path d="M5 7h2v3H5zM10 7h2v3h-2z" />
      </>;
    case "science_expert":
      return <>
        <path fillRule="evenodd" d="M5 1h6v1h-1v5h1v1h1v2h1v1h1v2h1v2H1v-2h1v-2h1v-1h1V8h1V7h1V2H5ZM7 2v6H6v1H5v2H4v1H3v2h10v-2h-1v-1h-1V9h-1V8H9V2Z" />
        {illustrated && <>
          <path fill="#d0efea" d="M7 2h2v6h1v1h1v2h1v1h1v2H3v-2h1v-1h1V9h1V8h1Z" />
          <path fill="#f7c269" d="M5 10h6v1h1v1h1v2H3v-2h1v-1h1Z" />
          <path fill="#d6902e" d="M11 12h2v2H7v-1h4Z" />
          <path fill="#fff" d="M5 12h2v1H5zM8 11h1v1H8Z" />
        </>}
        <path d="M5 9h3v1H5zm3 1h3v1H8Z" />
        {illustrated && <path fill="#309587" d="M12 3h2v2h-2zM3 5h1v1H3z" />}
      </>;
    case "researcher":
      return <>
        <path fillRule="evenodd" d="M0 3h2V2h4v1h2v1h1V3h2V2h4v1h1v11h-6v1H7v-1H0ZM1 4v9h5v1h2V5H7V4H6V3H2v1ZM9 5v9h1v-1h5V4h-1V3h-3v1h-1v1Z" />
        {illustrated && <>
          <path fill="#fce5ae" d="M1 4h1V3h4v1h1v1h1v9H6v-1H1Z" />
          <path fill="#c9e8ee" d="M9 5h1V4h1V3h3v1h1v9h-5v1H9Z" />
          <path fill="#df942e" d="M12 3h2v6h-1V8h-1Z" />
          <path fill="#84b4cc" d="M14 6h1v7h-5v1H9v-2h5Z" />
        </>}
        <path opacity={illustrated ? 0.55 : 1} d="M3 6h3v1H3zm0 3h3v1H3zm7 1h3v1h-3Z" />
      </>;
  }
}

export function ModeLinkIcon({ slug }: { slug: string }) {
  const mode = routes[slug];
  return mode ? <ChatModeIcon mode={mode} illustrated decorative /> : null;
}

type Props = { mode: WorkspaceChatMode; decorative?: boolean; illustrated?: boolean };

export function ChatModeIcon({ mode, decorative = false, illustrated = false }: Props) {
  return <svg className="chat-mode-icon" viewBox="0 0 16 16" width="16" height="16"
    fill="currentColor" shapeRendering="crispEdges"
    role={decorative ? undefined : "img"} aria-hidden={decorative || undefined}
    aria-label={decorative ? undefined : CHAT_MODE_LABELS[mode]}>
    <ModeGlyph mode={mode} illustrated={illustrated} />
  </svg>;
}
