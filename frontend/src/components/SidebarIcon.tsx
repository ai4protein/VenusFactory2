const icons = {
  chat: <path d="M5.5 4h13A2.5 2.5 0 0 1 21 6.5v9a2.5 2.5 0 0 1-2.5 2.5H10l-6 3v-3.5a2.5 2.5 0 0 1-1-2v-9A2.5 2.5 0 0 1 5.5 4ZM8 11h8" />,
  newChat: <path d="M12 4H6a3 3 0 0 0-3 3v11a3 3 0 0 0 3 3h11a3 3 0 0 0 3-3v-6M9 15l.75-3.75L18 3a2.12 2.12 0 0 1 3 3l-8.25 8.25L9 15ZM16 5l3 3" />,
  databases: <>
    <ellipse cx="12" cy="5" rx="8" ry="3" />
    <path d="M4 5v14a8 3 0 0 0 16 0V5M4 12a8 3 0 0 0 16 0" />
  </>,
  library: <path d="M4 4v16M9 4v16M14 5l4-1 3.5 15-4 1L14 5Z" />,
  settings: <>
    <circle cx="9" cy="7" r="2.5" />
    <circle cx="15" cy="17" r="2.5" />
    <path d="M3 7h3.5m5 0H21M3 17h9.5m5 0H21" />
  </>,
  models: <>
    <rect x="3" y="3" width="7" height="7" rx="1.5" />
    <rect x="14" y="3" width="7" height="7" rx="1.5" />
    <rect x="3" y="14" width="7" height="7" rx="1.5" />
    <rect x="14" y="14" width="7" height="7" rx="1.5" />
  </>,
  language: <>
    <circle cx="12" cy="12" r="9.5" />
    <ellipse cx="12" cy="12" rx="4" ry="9.5" />
    <path d="M2.5 12h19" />
  </>,
  manual: <path d="M12 6c-3-2-6-2-10-1v14c4-1 7-1 10 1 3-2 6-2 10-1V5c-4-1-7-1-10 1v14" />,
  environment: <path d="M3 6h3m4 0h11M3 12h11m4 0h3M3 18h5m4 0h9M6 4h4v4H6zM14 10h4v4h-4zM8 16h4v4H8z" />,
  panel: <>
    <rect x="3" y="4" width="18" height="16" rx="2.5" />
    <path d="M9 4v16" />
  </>,
};

export function SidebarIcon({ name }: { name: keyof typeof icons }) {
  return <svg aria-hidden="true" focusable="false" width="18" height="18" viewBox="0 0 24 24"
    className="app-sidebar-icon" fill="none" stroke="currentColor" strokeWidth="1.75"
    strokeLinecap="round" strokeLinejoin="round">
    {icons[name]}
  </svg>;
}
