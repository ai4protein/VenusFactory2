import { Link, Navigate, Outlet, useLocation } from 'react-router-dom';
import { useLayoutEffect, useRef } from 'react';
import { ResearchMark } from './ResearchMark';
import { JobHistory } from './JobHistory';
import { useLang } from '../lib/i18n';
import { modelPlazaRoute, plmDestinations } from '../lib/modelPlazaNavigation';
import '../model-platform.css';
import '../model-plaza-workspace.css';

const sections = [
  ['', 'Explore', '工具与模型'], ['profiles', 'Pfam profiles', 'Pfam 模型库'],
  ['rsi', 'RSI Plaza', 'RSI 广场'], ['training', 'Start PLMs', '启动 PLMs'],
  ['leaderboards', 'Leaderboards', '排行榜'],
];

type RuntimeMode = 'local' | 'online' | 'unknown';

function LocalModelPanel({ evaluation }: { evaluation: boolean }) {
  const { lang } = useLang();
  const zh = lang === 'zh';
  return <section className="mp-local-panel">
    <div className="mp-local-copy">
      <span className="mp-local-tag">
        <svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7"><rect x="3" y="4" width="18" height="13" rx="2"/><path d="M12 17v4M7 21h10"/></svg>
        {zh ? '仅本地版' : 'Local only'}
      </span>
      <h2>{evaluation ? (zh ? '评估自己的模型' : 'Evaluate your model') : (zh ? '用自己的模型预测' : 'Predict with your model')}</h2>
      <p>{evaluation
        ? (zh ? '在本地版中加载模型权重和测试集，查看各项评估指标。' : 'Load your checkpoint and test dataset in the local app to measure model performance.')
        : (zh ? '自定义权重需要在本地加载。在线版可直接用广场里的模型进行预测。' : 'Use the local app to load your own checkpoint. For online predictions, choose a model in Explore.')}</p>
      <div className="mp-local-actions">
        <Link className="mp-button primary" to={`/${lang}/models`}>{zh ? '浏览在线模型' : 'Explore online models'} →</Link>
        <Link to={`/${lang}/manual/${evaluation ? 'evaluation' : 'prediction'}`}>{zh ? '阅读指南' : 'Read guide'}</Link>
      </div>
    </div>
    <details className="mp-local-preview"><summary>{zh ? '预览本地设置' : 'Preview local settings'}</summary><Outlet /></details>
  </section>;
}

export function ModelPlazaLayout({ runtimeMode }: { runtimeMode: RuntimeMode }) {
  const { lang } = useLang(); const zh = lang === 'zh';
  const { pathname } = useLocation();
  const { section: active, tabular } = modelPlazaRoute(pathname);
  const custom = ['evaluation', 'predict'].includes(active);
  const localOnly = runtimeMode === 'online' && custom;
  const task = !localOnly && !tabular && (custom || active === 'training') ? active : undefined;
  const plms = plmDestinations.some(([key]) => key === active);
  const section = plms ? 'training' : active;
  const shell = useRef<HTMLElement>(null);
  const nav = useRef<HTMLElement>(null);
  useLayoutEffect(() => {
    // Scrolling the whole document can take the navigation bar and language switch off screen.
    shell.current?.closest('.vf2-main')?.scrollTo({ top: 0 });
    const selected = nav.current?.querySelector<HTMLElement>('[aria-current="page"]');
    if (selected && nav.current) {
      const container = nav.current.getBoundingClientRect();
      const item = selected.getBoundingClientRect();
      if (item.right > container.right) nav.current.scrollLeft += item.right - container.right;
      else if (item.left < container.left) nav.current.scrollLeft -= container.left - item.left;
    }
  }, [pathname]);
  return <section className="mp-shell" ref={shell}>
    <header className="mp-shell-header"><h1 className="vf-section-title"><ResearchMark kind="catalog"/>{zh ? '模型广场' : 'Model Plaza'}</h1>
      <JobHistory key={task || 'platform'} customTask={task} presentation="dialog" defer />
    </header>
    <nav ref={nav} className="mp-section-nav" aria-label={zh ? '模型广场导航' : 'Model plaza navigation'}>
      {sections.map(([path, en, cn]) => <Link key={path} to={`/${lang}/models${path ? '/' + path : ''}`}
        aria-current={section === path ? 'page' : undefined}>{zh ? cn : en}</Link>)}
    </nav>
    {plms && <div className="mp-plm-controls">
      <nav className="mp-plm-tasks" aria-label={zh ? 'PLM 任务' : 'PLM tasks'}>
        {plmDestinations.map(([path, en, cn]) => <Link key={path} to={`/${lang}/models/${path}`}
          aria-current={active === path ? 'page' : undefined}>{zh ? cn : en}</Link>)}
      </nav>
      {active === 'training' && <nav className="mp-training-nav" aria-label={zh ? '训练方式' : 'Training approach'}>
        <Link to={`/${lang}/models/training`} aria-current={!tabular ? 'page' : undefined}>{zh ? '蛋白模型微调' : 'Protein fine-tuning'}</Link>
        <Link to={`/${lang}/models/new`} aria-current={tabular ? 'page' : undefined}>{zh ? '实验数据建模' : 'Experimental data'}</Link>
      </nav>}
    </div>}
    {custom && runtimeMode === 'unknown' ? <div aria-busy="true" /> :
      localOnly ? <LocalModelPanel key={active} evaluation={active === 'evaluation'} /> : <Outlet />}
  </section>;
}

export function LegacyModelRedirect({ to }: { to: string }) {
  const { lang } = useLang(); const { search, hash } = useLocation();
  return <Navigate to={`/${lang}${to}${search}${hash}`} replace />;
}
