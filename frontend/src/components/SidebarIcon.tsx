const icons = {
  chat: "M1 1h14v11H8v1H6v1H4v1H2v-3H1zm2 2v7h1v2h1v-1h2v-1h6V3zM5 6h6v1H5z",
  newChat: "M2 1h8v2H3v10h10V6h2v8h-1v1H2v-1H1V2h1zM7 5h2v2h2v2H9v2H7V9H5V7h2zM12 1h3v3h-3z",
  library: "M1 2h5v12H1zm2 2v6h1V4zm4-2h2v12H7zm3 1h3v3h1v4h1v4h-3v-4h-1V6h-1z",
  settings: "M6 0h4v2h2V1h2v1h1v2h-1v2h2v4h-2v2h1v2h-1v1h-2v-1h-2v2H6v-2H4v1H2v-1H1v-2h1v-2H0V6h2V4H1V2h1V1h2v1h2zM6 5v1H5v4h1v1h4v-1h1V6h-1V5z",
  models: "M1 1h6v6H1zm2 2v2h2V3zm6-2h6v6H9zm2 2v2h2V3zM1 9h6v6H1zm2 2v2h2v-2zm6-2h6v6H9z",
  language: "M5 1h6v1h2v1h1v2h1v6h-1v2h-1v1h-2v1H5v-1H3v-1H2v-2H1V5h1V3h1V2h2zM3 7h2V4H4v1H3zm4 0h2V4H8V3H7zm4 0h2V5h-1V4h-1zm0 2v3h1v-1h1V9zM7 9v3h1v1h1V9zM3 9v2h1v1h1V9z",
  manual: "M0 2h6v1h4V2h6v11h-6v1H6v-1H0zm2 2v7h4v1h1V5H6V4zm12 0h-4v1H9v7h1v-1h4z",
  environment: "M1 3h3V2h3v1h8v1H7v1H4V4H1zm0 4h9V6h3v1h2v1h-2v1h-3V8H1zm0 4h4v-1h3v1h7v1H8v1H5v-1H1z",
  panel: "M1 2h14v12H1zm2 2v8h2V4zm4 0v8h6V4z",
};

export function SidebarIcon({ name }: { name: keyof typeof icons }) {
  return <svg aria-hidden="true" viewBox="0 0 16 16" className="app-sidebar-icon" shapeRendering="crispEdges">
    <path fill="currentColor" fillRule="evenodd" d={icons[name]} />
  </svg>;
}
