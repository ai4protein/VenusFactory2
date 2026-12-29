import { Component, useEffect, useRef, type ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import { useLang } from "../lib/i18n";
import { markFailedRoute } from "../lib/routeRecovery";
import "./RouteBoundary.css";

function PageUnavailable() {
  const { lang } = useLang();
  const { pathname } = useLocation();
  const title = useRef<HTMLHeadingElement>(null);
  const zh = lang === "zh";
  const home = "/" + lang;
  const onHome = pathname === home || pathname === home + "/";
  useEffect(() => { title.current?.focus(); }, []);
  return <main className="route-unavailable">
    <section aria-labelledby="route-unavailable-title">
      <div className="vf-section-title">VenusFactory<sup>2</sup></div>
      <h1 id="route-unavailable-title" ref={title} tabIndex={-1}>
        {zh ? "此页面暂时无法显示" : "This page could not be displayed"}
      </h1>
      <p>{zh ? "请检查网络连接后重新加载。页面将保留当前网址和检索条件。" :
        "Check your connection and reload. The address and search filters will stay the same."}</p>
      <nav aria-label={zh ? "页面恢复" : "Page recovery"}>
        <button type="button" onClick={() => window.location.reload()}>{zh ? "重新加载" : "Reload page"}</button>
        <Link to={onHome ? home + "/manual/index" : home}>
          {onHome ? (zh ? "使用手册" : "Manual") : (zh ? "返回首页" : "Back to home")}
        </Link>
      </nav>
    </section>
  </main>;
}

type BoundaryProps = { route: string; pathname: string; children: ReactNode };
type BoundaryState = { route: string; failed: boolean };

// A rejected lazy import stays rejected for this document. Offer an explicit
// reload or a working route, without a reload loop or remounting healthy pages.
class PageBoundary extends Component<BoundaryProps, BoundaryState> {
  state = { route: this.props.route, failed: false };

  static getDerivedStateFromProps(props: BoundaryProps, state: BoundaryState) {
    return props.route === state.route ? null : { route: props.route, failed: false };
  }

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch(error: unknown) {
    markFailedRoute(this.props.pathname, error);
  }

  render() {
    return this.state.failed ? <PageUnavailable /> : this.props.children;
  }
}

export function RouteBoundary({ children }: { children: ReactNode }) {
  const location = useLocation();
  return <PageBoundary route={location.key} pathname={location.pathname}>{children}</PageBoundary>;
}
