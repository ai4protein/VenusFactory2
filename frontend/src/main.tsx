import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import { LanguageProvider } from "./lib/i18n";
import "highlight.js/styles/github.css";
import "@fontsource/jersey-10/latin-400.css";
import "./styles.css";
import "./research-workspace.css";
import "./conversation.css";
import "./research-pages.css";
import "./app-sidebar.css";
import "./legacy-tools.css";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <BrowserRouter>
      <LanguageProvider>
        <App />
      </LanguageProvider>
    </BrowserRouter>
  </React.StrictMode>
);
