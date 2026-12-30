type ResearchMarkKind = "catalog" | "database" | "library" | "folder" | "project" | "search" | "analytics";

// Keep the same 16-unit grid and ink, teal and amber palette as ChatModeIcon.
// These marks identify sections. Small controls and data use regular type.
function Drawing({ kind }: { kind: ResearchMarkKind }) {
  switch (kind) {
    case "database":
      return <>
        <path d="M4 1h8v1h2v1h1v10h-1v1h-2v1H4v-1H2v-1H1V3h1V2h2Z"/>
        <path fill="#bde8dd" d="M4 2h8v1h2v1h-2v1H4V4H2V3h2Z"/>
        <path fill="#71b9ae" d="M2 5h2v1h8V5h2v3h-2v1H4V8H2Zm0 4h2v1h8V9h2v3h-2v1H4v-1H2Z"/>
        <path fill="#fff" d="M4 3h4v1H4zM3 6h1v2H3zM3 10h1v2H3z"/>
        <path fill="#e5a43b" d="M11 7h2v1h-2zM11 11h2v1h-2z"/>
      </>;
    case "catalog":
      return <>
        {[8, 5, 2].map((y, i) => <g key={y} transform={`translate(0 ${y})`}>
          <path d="M6 0h4v1h2v1h2v1h2v2h-2v1h-2v1h-2v1H6V7H4V6H2V5H0V3h2V2h2V1h2Z"/>
          <path fill={["#71b9ae", "#bde8dd", "#fce5ae"][i]} d="M6 1h4v1h2v1h2v1h-2v1h-2v1H6V5H4V4H2V3h2V2h2Z"/>
          <path fill={i === 2 ? "#e5a43b" : "#3f9084"} d="M10 4h2V3h2v1h-2v1h-2v1H7V5h3Z"/>
        </g>)}
        <path fill="#fff" d="M6 4h3v1H6zM4 5h2v1H4z"/>
      </>;
    case "library":
      return <>
        <path d="M1 3h4V1h4v4h1V3h4v3h1v4h1v5H0v-1h1Z"/>
        <path fill="#bde8dd" d="M2 4h2v10H2zm5-2h1v12H6V2Z"/>
        <path fill="#71b9ae" d="M6 2h1v12H6Z"/>
        <path fill="#fce5ae" d="M11 4h2v2h1v4h1v4h-3v-4h-1V6Z"/>
        <path fill="#e5a43b" d="M11 6h3v1h-3zm1 6h3v2h-3Z"/>
        <path d="M2 5h2v1H2zm4 0h2v1H6zm-4 6h2v1H2zm4 0h2v1H6Z"/>
      </>;
    case "folder":
      return <>
        <path d="M1 2h5v1h1v1h7v4h2v3h-1v3h-1v1H1v-1H0V3h1Z"/>
        <path fill="#71b9ae" d="M1 3h5v1h1v1h6v3H3v2H2v3H1Z"/>
        <path fill="#fff" d="M3 6h9v2H3Z"/>
        <path fill="#fce5ae" d="M3 9h12v2h-1v3H2v-3h1Z"/>
        <path fill="#e5a43b" d="M14 9h1v2h-1v3H2v-1h11v-2h1Z"/>
        <path d="M5 10h4v1H5Z"/>
      </>;
    case "project":
    case "analytics":
      return <>
        <path d="M1 3h2V1h8v1h1v1h1v1h1v10h-2v2H1Z"/>
        <path fill="#71b9ae" d="M2 4h1v10h8v1H2Z"/>
        <path fill="#e0f4ef" d="M4 2h6v3h3v8H4Z"/>
        <path fill="#e5a43b" d="M11 2v1h1v1h1v1h-2Z"/>
        {kind === "project" ? <>
          <path d="M5 4h4v1H5zM5 7h7v1H5zm0 2h5v1H5Z"/>
          <path fill="#e5a43b" d="M9 11h3v5h-1v-1h-1v1H9Z"/>
        </> : <>
          <path d="M5 9h2v3H5zm3-2h2v5H8Z"/>
          <path fill="#ce8721" d="M11 6h1v6h-1Z"/>
        </>}
      </>;
    case "search":
      return <>
        <path d="M4 1h5v1h2v2h1v5h-1v1h1v1h2v2h1v2h-2v-1h-2v-2h-1v-1H9v1H4v-1H2V9H1V4h1V2h2Z"/>
        <path fill="#bde8dd" d="M4 2h5v1h1v1h1v5h-1v1H9v1H4v-1H3V9H2V4h1V3h1Z"/>
        <path fill="#fff" d="M4 4h3v1H5v2H4Z"/>
        <path fill="#e5a43b" d="M11 11h1v1h1v1h-1v-1h-1Z"/>
      </>;
  }
}

export function ResearchMark({ kind, size = 32 }: { kind: ResearchMarkKind; size?: 16 | 32 | 48 }) {
  return <svg className="vf-research-mark" width={size} height={size} viewBox="0 0 16 16"
    fill="currentColor" shapeRendering="crispEdges" aria-hidden="true" focusable="false">
    <Drawing kind={kind} />
  </svg>;
}
