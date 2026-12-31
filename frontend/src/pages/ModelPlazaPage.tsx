import { lazy, Suspense, useEffect, useMemo, useState, useRef } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { isTask, plazaByTask, tasks } from '../lib/modelTasks';
import { useCatalogParams } from '../lib/useCatalogParams';
import { useLang } from '../lib/i18n';
import { unavailableLabel } from '../lib/capabilityAvailability';
import { Catalog, ModelCard, plazaCategories, categoryNames, platform, sourceNames, modelTypeNames } from '../lib/modelPlatform';
import { familyKey, groupModels } from '../lib/plazaGroups';
import { modelWorkspaceRoute } from '../lib/modelPlazaNavigation';
import { publicCatalogTerm } from '../lib/modelProvenance';
import { catalogQuery, checkedCatalog, incompleteCatalog, modelView, plazaCount } from '../lib/catalogSearch';
import { ModalDialog } from '../components/ModalDialog';
import { CatalogCard, CatalogTable } from '../components/CatalogEntries';
import { ResearchMark } from '../components/ResearchMark';
import '../model-platform.css';
import './PlazaExplore.css';
import { ProfileMatches, useProfileSearch } from '../profiles/ProfileMatches';

const RegisteredToolDrawer = lazy(() => import('../components/RegisteredToolDrawer').then(m => ({ default: m.RegisteredToolDrawer })));
const ModelDrawer = lazy(() => import('../components/ModelPredictionDrawer').then(m => ({ default: m.ModelPredictionDrawer })));
const suggestions = [
  ['Solubility', 'Solubility', '溶解度'], ['Stability', 'Stability', '稳定性'],
  ['Kcat', 'Enzyme kinetics', '酶催化动力学'], ['Protein descriptors', 'Protein properties', '理化性质'],
];
const pageSize = 18;
const batchSize = 100;

export function ModelPlazaPage() {
  const { lang } = useLang();
  const zh = lang === 'zh', i = zh ? 1 : 0;
  const navigate = useNavigate();
  const [params, setParams] = useCatalogParams();
  const mine = params.get('view') === 'mine', selectedId = params.get('model');
  const location = useLocation();
  const rawQuery = params.get('q') || '';
  const query = catalogQuery(rawQuery), category = params.get('category') || '';
  const source = params.get('source') || '', kind = params.get('kind') || '';
  const top = useRef<HTMLDivElement>(null);
  const modelsOnly = kind === 'model' || kind === 'inference';
  const platformOnly = !mine && source === 'platform';
  // The unfiltered public list can also split one family between two server pages.
  const collect = modelsOnly || platformOnly || kind === 'finetuned' || (!mine && !source && !kind);
  // Tasks split several server categories. Apply them only to a complete
  // collection. Existing category URLs and paged personal views stay intact.
  const byTask = !mine && !category && collect && (platformOnly || (!source && !kind)) && kind !== 'tool';
  const task = byTask ? params.get('task') || '' : '';
  const showProfiles = !mine && !task && !category && !source && !kind;
  const matches = useProfileSearch(showProfiles ? query : undefined);
  const waitForProfiles = showProfiles && !!query && !matches;
  const requestFilters = JSON.stringify([query, category, source, mine, kind]);
  const filterKey = JSON.stringify([requestFilters, task]);
  const [position, setPosition] = useState({ filterKey, page: 0, batch: 0 });
  const { page, batch } = position.filterKey === filterKey ? position : { page: 0, batch: 0 };
  const requestKey = requestFilters + '/' + batch;
  const [response, setResponse] = useState<{ key: string; data?: Catalog; error?: string }>();
  // A failed or pending request must never display another query's results,
  // especially when switching from the shared catalog to private models.
  const current = response?.key === requestKey ? response : undefined;
  const catalog = current?.data;
  const partial = catalog && incompleteCatalog(catalog);
  const error = current?.error;
  const [notice, setNotice] = useState('');
  const [refreshing, setRefreshing] = useState(true);
  const [revision, setRevision] = useState(0);
  const loading = !current || refreshing;
  const [linked, setLinked] = useState<ModelCard>();
  const initialFocus = useRef<HTMLElement | null>(null);
  const [list, setList] = useState(false);

  function change(values: Record<string, string>, replace = false, state?: unknown) {
    const next = new URLSearchParams(params);
    if ('source' in values || 'kind' in values || 'category' in values) next.delete('task');
    for (const [key, value] of Object.entries(values)) value ? next.set(key, value) : next.delete(key);
    setParams(next, { replace, state });
  }
  useEffect(() => {
    if (params.has('mode') || rawQuery !== query) {
      const next = new URLSearchParams(params);
      next.delete('mode');
      if (rawQuery !== query) next.set('q', query);
      setParams(next, { replace: true });
    }
  }, [params, setParams, rawQuery, query]);
  useEffect(() => {
    setNotice('');
    setPosition({ filterKey, page: 0, batch: 0 });
  }, [filterKey]);

  // Fetch bounded batches. Group locally before displaying pages so variants stay together.
  useEffect(() => {
    let alive = true;
    const filters = new URLSearchParams({
      query: publicCatalogTerm(query, mine), category: collect ? '' : category, source, mine: String(mine),
      kind: modelsOnly ? 'model' : '', model_type: modelsOnly ? '' : kind, limit: String(batchSize),
    });
    const fetchBatch = (offset: number) => {
      if (!alive) throw new Error('Superseded catalog query');
      return platform<Catalog>('/catalog?' + filters + '&offset=' + offset);
    };
    setRefreshing(true);
    const timer = setTimeout(async () => {
      try {
        const result = collect
          ? await modelView(fetchBatch, category, kind === 'inference', { platform: platformOnly, kind })
          : checkedCatalog(await fetchBatch(batch * batchSize));
        if (alive) setResponse({ key: requestKey, data: result });
      } catch {
        if (alive) setResponse({ key: requestKey, error: 'catalog' });
      } finally {
        if (alive) setRefreshing(false);
      }
    }, query ? 180 : 0);
    return () => { alive = false; clearTimeout(timer); };
  }, [query, category, source, mine, kind, revision, batch, requestKey, modelsOnly, collect, platformOnly]);
  useEffect(() => {
    const refresh = () => { if (document.visibilityState !== 'hidden') setRevision(r => r + 1); };
    window.addEventListener('focus', refresh);
    return () => window.removeEventListener('focus', refresh);
  }, []);

  const taskView = useMemo(() => byTask ? plazaByTask(catalog?.items ?? [], task) : undefined, [byTask, catalog, task]);
  const groups = useMemo(() => groupModels(taskView?.visible ?? catalog?.items ?? []), [catalog, taskView]);
  const activeGroup = selectedId ? groups.find(g => g.variants.some(m => m.id === selectedId)) : undefined;
  const known = activeGroup?.variants.find(m => m.id === selectedId);
  const selected = known || (linked?.id === selectedId ? linked : undefined);
  const variants = activeGroup?.variants;
  useEffect(() => {
    if (!selectedId || selected || loading) return;
    let alive = true;
    const path = selectedId.startsWith('tool:') ? '/tools/' : '/models/';
    void platform<ModelCard>(path + encodeURIComponent(selectedId)).then(m => {
      if (!alive) return;
      if (['scientist', 'capability'].includes(m.adapter) || m.source === 'scientist') navigate('/' + lang + '/models/rsi');
      else setLinked(m);
    }).catch(e => { if (alive) setNotice(e.message); });
    return () => { alive = false; };
  }, [selectedId, selected, loading, lang, navigate]);

  useEffect(() => {
    if (!selectedId && initialFocus.current) {
      initialFocus.current.focus({ preventScroll: true });
      initialFocus.current = null;
    }
  }, [selectedId]);
  function closeModel() {
    // A drawer opened from this list owns its history entry. A direct link
    // must stay inside the app when dismissed.
    const withoutDrawer = new URLSearchParams(params);
    withoutDrawer.delete('model');
    if (location.state?.plazaReturn === withoutDrawer.toString()) navigate(-1);
    else change({ model: '' }, true);
  }
  function chooseModel(m: ModelCard) {
    if (m.available === false) { setNotice(unavailableLabel(m, zh)); return; }
    setNotice('');
    if (m.category === 'foundation') navigate('/' + lang + modelWorkspaceRoute(m));
    else {
      initialFocus.current = document.activeElement as HTMLElement;
      change({ model: m.id }, false, { plazaReturn: params.toString() });
    }
  }
  const activePage = Math.max(0, Math.min(page, Math.ceil(groups.length / pageSize) - 1));
  const hasNext = !collect && (batch + 1) * batchSize < (catalog?.total || 0);
  const visibleGroups = groups.slice(activePage * pageSize, (activePage + 1) * pageSize);
  const hasFilters = !!(query || category || task || source || kind);
  function turnPage(direction: number) {
    const next = activePage + direction;
    if (next < 0 || next * pageSize >= groups.length) {
      setPosition({ filterKey, batch: batch + direction, page: next < 0 ? batchSize : 0 });
    } else setPosition({ filterKey, batch, page: next });
    top.current?.scrollIntoView({ block: 'start' });
  }
  const currentGroup = byTask ? task : category;
  const groupIds = ['', ...(taskView?.keys ?? plazaCategories)];
  function categoryLabel(key: string) {
    if (!key) return zh ? '全部功能' : 'All functions';
    if (!byTask) return categoryNames[key]?.[i] || key;
    if (isTask(key)) return tasks[key].label[i];
    if (key === 'shared') return zh ? '其他来源' : 'Other sources';
    const categoryId = key.slice('tools-'.length);
    if (key.startsWith('tools-')) return (zh ? '工具 · ' : 'Tools · ') + (categoryNames[categoryId]?.[i] || categoryId);
    return zh ? '未知功能' : 'Unknown task';
  }
  const chooseGroup = (key: string) => change(byTask ? { task: key } : { category: key });
  const count = (key: string) => {
    if (!catalog || partial) return '–';
    if (taskView) return taskView.count(key);
    return key ? catalog.categories[key] ?? 0 : Object.values(catalog.categories).reduce((a, b) => a + b, 0);
  };
  const total = catalog && (taskView?.visible.length ?? catalog.total);
  const filters = <>
    <select aria-label={zh ? '来源' : 'Source'} value={source} onChange={e => change({ source: e.target.value })}>
      <option value="">{zh ? '全部来源' : 'All sources'}</option>
      {Object.entries(sourceNames).map(([k, v]) => <option key={k} value={k}>{v[i]}</option>)}
    </select>
    <select aria-label={zh ? '条目类型' : 'Item type'} value={kind} onChange={e => change({ kind: e.target.value })}>
      <option value="">{zh ? '全部类型' : 'All types'}</option>
      <option value="model">{zh ? '模型版本' : 'Model variants'}</option>
      <option value="inference">{zh ? '已启用推理' : 'Inference enabled'}</option>
      <option value="tool">{zh ? '工具' : 'Tools'}</option>
      {Object.entries(modelTypeNames).filter(([k]) => k !== 'tool').map(([k, v]) => <option key={k} value={k}>{v[i]}</option>)}
    </select>
  </>;
  const clear = () => change({ q: '', category: '', source: '', kind: '' });
  const activeFilters = [
    { key: byTask ? 'task' : 'category', label: currentGroup && categoryLabel(currentGroup) },
    { key: 'source', label: sourceNames[source]?.[i] || source },
    { key: 'kind', label: kind === 'model' ? (zh ? '模型版本' : 'Model variants')
      : kind === 'inference' ? (zh ? '已启用推理' : 'Inference enabled') : modelTypeNames[kind]?.[i] || kind },
  ].filter(filter => filter.label);
  return <div className="mp-page mp-explore-page">
    {notice && <div className="mp-cap-notice" role="status">{notice}<button aria-label={zh ? '关闭提示' : 'Dismiss notice'} onClick={() => {
      setNotice('');
      if (selectedId && !selected) closeModel();
    }}>×</button></div>}
    <div className="px-rail" ref={top}>
      <div className="px-views">
        <button aria-pressed={!mine} onClick={() => setParams({})}>{zh ? '工具与模型' : 'Tools & models'}</button>
        <button aria-pressed={mine} onClick={() => setParams({ view: 'mine' })}>{zh ? '我的模型' : 'My models'}</button>
      </div>
      <div className="mp-search">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true"><circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/></svg>
        <input maxLength={200} aria-label={zh ? '搜索工具与模型' : 'Search tools and models'} placeholder={zh ? '按名称或性质搜索' : 'Name or property'} value={query}
          onChange={e => change({ q: e.target.value }, true)}/>
        {query && <button aria-label={zh ? '清空搜索' : 'Clear search'} onClick={() => change({ q: '' })}>×</button>}
      </div>
      <div className="px-layout">
        {[false, true].map(v => <button key={String(v)} aria-label={v ? (zh ? '列表视图' : 'List view') : (zh ? '卡片视图' : 'Grid view')} aria-pressed={list === v} onClick={() => setList(v)}>
          <svg width="18" height="18" viewBox="0 0 20 20" stroke="currentColor" strokeWidth="1.6" fill="none" aria-hidden="true">
            <path d={v ? 'M2 4h2m3 0h11M2 10h2m3 0h11M2 16h2m3 0h11' : 'M3 3h5v5H3zM12 3h5v5h-5zM3 12h5v5H3zM12 12h5v5h-5z'}/>
          </svg>
        </button>)}
      </div>
    </div>
    <div className="mp-mobile-filters">
      <select className="mp-mobile-category" aria-label={zh ? '功能分类' : 'Function category'} value={currentGroup} onChange={e => chooseGroup(e.target.value)}>
        {groupIds.map(k => <option key={k} value={k}>{categoryLabel(k)}{(k || !matches?.count) && <> · {count(k)}</>}</option>)}
      </select>
      {filters}
    </div>
    <div className="mp-explore">
      <aside className="mp-filters" aria-label={zh ? '筛选模型与工具' : 'Filter models and tools'}>
        <div className="mp-filter-label">{zh ? '功能分类' : 'Function'}</div>
        {groupIds.map(k => <button key={k} aria-pressed={currentGroup === k} className={currentGroup === k ? 'active' : ''}
          onClick={() => chooseGroup(k)}><span>{categoryLabel(k)}</span>{(k || !matches?.count) && <small>{count(k)}</small>}</button>)}
        <div className="px-refine">{filters}</div>
      </aside>
      <section className="mp-catalog" aria-label={zh ? '搜索结果' : 'Search results'}>
        <div className="px-summary">
          <span role="status">{partial ? (zh ? '部分结果' : 'Partial results') : plazaCount(total, kind, zh, showProfiles ? matches?.count : undefined, groups)}</span>
          {!mine && !task && <div className="mp-task-shortcuts" aria-label={zh ? '常用预测性质' : 'Common properties'}>
            {suggestions.map(([value, en, cn]) => <button key={value} type="button" aria-pressed={query === value}
              onClick={() => change({ q: query === value ? '' : value })}>{zh ? cn : en}</button>)}
          </div>}
          {hasFilters && <button className="px-clear" onClick={clear}>{zh ? '重置' : 'Reset'}</button>}
        </div>
        {showProfiles && <ProfileMatches term={query} result={matches} />}
        {activeFilters.length > 0 && <div className="px-active-filters">
          {activeFilters.map(({ key, label }) => <button key={key} type="button"
            aria-label={(zh ? '移除筛选条件 ' : 'Remove filter ') + label} onClick={() => change({ [key]: '' })}>
            {label} <span aria-hidden="true">×</span>
          </button>)}
        </div>}
        {isTask(task) && <p className="px-task-purpose">{tasks[task].purpose[i]}</p>}
        {(error || partial) ? <p role="alert" className="mp-error">
          {error ? (zh ? '目录加载失败，请检查连接后重试' : 'Unable to load the catalog. Check your connection and try again.')
            : (zh ? '部分来源暂时无法加载' : 'Some sources could not be loaded')} · <button disabled={loading} onClick={() => setRevision(r => r + 1)}>{zh ? '重试' : 'Retry'}</button>
        </p> : null}
        <div aria-busy={loading}>
          {list && visibleGroups.length > 0
            ? <CatalogTable groups={visibleGroups} zh={zh} open={chooseModel}/>
            : <div className="mp-grid">
              {loading && !catalog && Array.from({ length: 6 }, (_, n) => <div key={n} className="mp-card mp-card-skeleton" aria-hidden="true"><span/><span/><span/></div>)}
              {visibleGroups.map(g => <CatalogCard key={g.key} group={g} zh={zh} open={chooseModel}/>)}
            </div>}
        </div>
        {!loading && !error && !partial && !groups.length && !waitForProfiles && !matches?.count && <div className="mp-empty">
          <ResearchMark kind={mine && !hasFilters ? 'catalog' : 'search'} size={48}/>
          {mine && !hasFilters ? <><h2>{zh ? '从你的数据开始' : 'Start with your data'}</h2>
            <Link className="mp-button primary" to={'/' + lang + '/models/new'}>{zh ? '创建模型' : 'Create a model'}</Link></>
            : <><h2>{zh ? '服务端目录没有匹配项' : 'No matches in the server catalog'}</h2>
              <button className="mp-button" onClick={clear}>{zh ? '清空筛选' : 'Clear filters'}</button></>}
        </div>}
        {(groups.length > pageSize || batch > 0 || hasNext) && <div className="mp-pagination">
          <button disabled={loading || (!batch && !activePage)} onClick={() => turnPage(-1)}>← {zh ? '上一页' : 'Previous'}</button>
          {!batch && !hasNext && <span>{activePage + 1} / {Math.ceil(groups.length / pageSize)}</span>}
          <button disabled={loading || (!hasNext && (activePage + 1) * pageSize >= groups.length)} onClick={() => turnPage(1)}>{zh ? '下一页' : 'Next'} →</button>
        </div>}
      </section>
    </div>
    {selected && <Suspense fallback={<ModalDialog className="mp-overlay" label={selected.name} onDismiss={closeModel}><section className="mp-drawer"><header><h2>{selected.name}</h2><button className="mp-close" aria-label={zh ? "关闭" : "Close"} onClick={closeModel}>×</button></header><p role="status">{zh ? "正在加载…" : "Loading…"}</p></section></ModalDialog>}>{(selected.adapter === 'registered-tool' ? <RegisteredToolDrawer key={selected.id} tool={selected} onClose={closeModel}/> : <ModelDrawer key={familyKey(selected)} model={selected} variants={variants} onVariant={id => change({ model: id }, true, location.state)} onClose={closeModel} onUpdate={() => setRevision(r => r + 1)}/>)}</Suspense>}
  </div>;
}
