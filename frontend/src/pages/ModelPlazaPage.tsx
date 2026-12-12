import { Fragment, lazy, Suspense, useEffect, useMemo, useState, useRef } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { useLang } from '../lib/i18n';
import { unavailableLabel } from '../lib/capabilityAvailability';
import { Catalog, ModelCard, plazaCategories, categoryNames, platform, sourceNames, modelTypeNames } from '../lib/modelPlatform';
import { familyKey, groupModels, inputLabel, outputLabel, type PlazaGroup } from '../lib/plazaGroups';
import { modelWorkspaceRoute } from '../lib/modelPlazaNavigation';
import { ModelGlyph } from '../components/ModelPlatformShared';
import '../model-platform.css';
import './PlazaExplore.css';

const RegisteredToolDrawer = lazy(() => import('../components/RegisteredToolDrawer').then(m => ({ default: m.RegisteredToolDrawer })));
const ModelDrawer = lazy(() => import('../components/ModelPredictionDrawer').then(m => ({ default: m.ModelPredictionDrawer })));
const suggestions = [
  ['Solubility', 'Solubility', '溶解度'], ['Stability', 'Stability', '稳定性'],
  ['Kcat', 'Enzyme kinetics', '酶催化动力学'], ['Protein descriptors', 'Protein properties', '理化性质'],
];
const pageSize = 18;
const batchSize = 100;

function CatalogCard({ group, zh, open }: { group: PlazaGroup; zh: boolean; open: (model: ModelCard) => void }) {
  const { model: m, title, variants } = group;
  const unavailable = m.available === false;
  const meta = m.visibility === 'private' ? (zh ? '仅自己' : 'Private')
    : m.source !== 'platform' ? sourceNames[m.source]?.[zh ? 1 : 0] || m.source
    : categoryNames[m.category]?.[zh ? 1 : 0];
  const action = unavailable ? unavailableLabel(m, zh) : m.category === 'foundation' ? (zh ? '微调模型' : 'Fine-tune model')
    : m.node_kind === 'tool' ? (zh ? '使用工具' : 'Use tool') : (zh ? '使用模型' : 'Use model');
  const description = m.description && m.description !== m.name ? m.description : outputLabel(m, zh);
  return <article className={'mp-card' + (unavailable ? ' is-unavailable' : '')} title={unavailable ? action : description}>
    <button className="mp-card-main" aria-disabled={unavailable} onClick={() => open(m)}>
      <span className="px-heading">
        <span className={'mp-model-mark compact ' + m.category}><ModelGlyph kind={m.category} size={20}/></span>
        <span className="px-name">
          <small>{meta}</small>
          <h2>{title.split('_').map((part, i) =>
            <Fragment key={i}>{i > 0 && <>_<wbr /></>}{part}</Fragment>
          )}</h2>
        </span>
      </span>
      <span className="px-purpose">{description}</span>
      <span className="px-card-foot">
        <span>{inputLabel(m, zh)}</span>
        {variants.length > 1 && <span className="px-variants">{variants.length} {zh ? '种骨干' : 'backbones'}</span>}
        <span className="px-open" aria-label={action}>{unavailable ? action : <><span>{action}</span> →</>}</span>
      </span>
    </button>
  </article>;
}

export function ModelPlazaPage() {
  const { lang } = useLang();
  const zh = lang === 'zh', i = zh ? 1 : 0;
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const mine = params.get('view') === 'mine', selectedId = params.get('model');
  const query = params.get('q') || '', category = params.get('category') || '';
  const source = params.get('source') || '', kind = params.get('kind') || '';
  const [page, setPage] = useState(0);
  const top = useRef<HTMLDivElement>(null);
  const [batch, setBatch] = useState(0);
  const [catalog, setCatalog] = useState<Catalog>();
  const [error, setError] = useState(''), [notice, setNotice] = useState('');
  const [loading, setLoading] = useState(true), [revision, setRevision] = useState(0);
  const [linked, setLinked] = useState<ModelCard>();
  const initialFocus = useRef<HTMLElement | null>(null);
  const [list, setList] = useState(false);

  function change(values: Record<string, string>, replace = false) {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(values)) value ? next.set(key, value) : next.delete(key);
    setParams(next, { replace });
  }
  useEffect(() => {
    if (params.has('mode')) {
      const next = new URLSearchParams(params);
      next.delete('mode');
      setParams(next, { replace: true });
    }
  }, [params, setParams]);
  useEffect(() => { setPage(0); setBatch(0); }, [query, category, source, mine, kind]);

  // Fetch bounded batches. Group locally before displaying pages so variants stay together.
  useEffect(() => {
    let alive = true;
    const filters = new URLSearchParams({ query: query.trim().slice(0, 200), category, source, mine: String(mine),
      kind: ['model', 'tool'].includes(kind) ? kind : '', model_type: ['model', 'tool'].includes(kind) ? '' : kind,
      limit: String(batchSize) });
    const fetchBatch = (offset: number) => platform<Catalog>('/catalog?' + filters + '&offset=' + offset);
    setLoading(true);
    const timer = setTimeout(async () => {
      try {
        const first = await fetchBatch(batch * batchSize);
        if (!alive) return;
        setCatalog(first);
        setError('');
      } catch (e) {
        if (alive) setError((e as Error).message);
      } finally {
        if (alive) setLoading(false);
      }
    }, query ? 180 : 0);
    return () => { alive = false; clearTimeout(timer); };
  }, [query, category, source, mine, kind, revision, batch]);
  useEffect(() => {
    const refresh = () => { if (document.visibilityState !== 'hidden') setRevision(r => r + 1); };
    window.addEventListener('focus', refresh);
    return () => window.removeEventListener('focus', refresh);
  }, []);

  const groups = useMemo(() => groupModels(catalog?.items || []), [catalog]);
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
  function closeModel() { change({ model: '' }, true); }
  function chooseModel(m: ModelCard) {
    if (m.available === false) { setNotice(unavailableLabel(m, zh)); return; }
    setNotice('');
    if (m.category === 'foundation') navigate('/' + lang + modelWorkspaceRoute(m));
    else {
      initialFocus.current = document.activeElement as HTMLElement;
      change({ model: m.id });
    }
  }
  const activePage = Math.max(0, Math.min(page, Math.ceil(groups.length / pageSize) - 1));
  const hasNext = (batch + 1) * batchSize < (catalog?.total || 0);
  const hasFilters = !!(query || category || source || kind);
  function turnPage(direction: number) {
    const next = activePage + direction;
    if (next < 0 || next * pageSize >= groups.length) {
      setBatch(b => b + direction);
      setPage(next < 0 ? batchSize : 0);
    } else setPage(next);
    top.current?.scrollIntoView({ block: 'start' });
  }
  const categoryLabel = (key: string) => key ? categoryNames[key][i] : zh ? '全部功能' : 'All functions';
  const count = (key: string) => !catalog ? '–' : key ? catalog.categories[key] ?? 0 : Object.values(catalog.categories).reduce((a, b) => a + b, 0);
  const filters = <>
    <select aria-label={zh ? '来源' : 'Source'} value={source} onChange={e => change({ source: e.target.value })}>
      <option value="">{zh ? '全部来源' : 'All sources'}</option>
      {Object.entries(sourceNames).map(([k, v]) => <option key={k} value={k}>{v[i]}</option>)}
    </select>
    <select aria-label={zh ? '条目类型' : 'Item type'} value={kind} onChange={e => change({ kind: e.target.value })}>
      <option value="">{zh ? '全部类型' : 'All types'}</option>
      <option value="model">{zh ? '模型' : 'Models'}</option>
      <option value="tool">{zh ? '工具' : 'Tools'}</option>
      {Object.entries(modelTypeNames).filter(([k]) => k !== 'tool').map(([k, v]) => <option key={k} value={k}>{v[i]}</option>)}
    </select>
  </>;
  const clear = () => setParams(mine ? { view: 'mine' } : {});
  return <div className="mp-page mp-explore-page">
    {notice && <div className="mp-cap-notice" role="status">{notice}<button aria-label={zh ? '关闭提示' : 'Dismiss notice'} onClick={() => setNotice('')}>×</button></div>}
    <div className="px-rail" ref={top}>
      <div className="px-views">
        <button aria-pressed={!mine} onClick={() => setParams({})}>{zh ? '工具与模型' : 'Tools & models'}</button>
        <button aria-pressed={mine} onClick={() => setParams({ view: 'mine' })}>{zh ? '我的模型' : 'My models'}</button>
      </div>
      <div className="mp-search">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true"><circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/></svg>
        <input maxLength={200} aria-label={zh ? '搜索工具与模型' : 'Search tools and models'} placeholder={zh ? '搜索名称、模型或预测性质' : 'Search by name, model or property'} value={query}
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
      <select className="mp-mobile-category" aria-label={zh ? '功能分类' : 'Function category'} value={category} onChange={e => change({ category: e.target.value })}>
        {['', ...plazaCategories].map(k => <option key={k} value={k}>{categoryLabel(k)} · {count(k)}</option>)}
      </select>
      {filters}
    </div>
    <div className="mp-explore">
      <aside className="mp-filters">
        <div className="mp-filter-label">{zh ? '功能分类' : 'Function'}</div>
        {['', ...plazaCategories].map(k => <button key={k} aria-pressed={category === k} className={category === k ? 'active' : ''}
          onClick={() => change({ category: k })}><span>{categoryLabel(k)}</span><small>{count(k)}</small></button>)}
        <div className="px-refine">{filters}</div>
      </aside>
      <section className="mp-catalog">
        <div className="px-summary">
          <span role="status">{catalog?.total ?? '–'} {zh ? '个模型与工具' : 'models & tools'}</span>
          {!mine && <div className="mp-task-shortcuts" aria-label={zh ? '常用预测性质' : 'Common properties'}>
            {suggestions.map(([value, en, cn]) => <button key={value} type="button" aria-pressed={query === value}
              onClick={() => setParams(query === value ? {} : { q: value })}>{zh ? cn : en}</button>)}
          </div>}
          {hasFilters && <button className="px-clear" onClick={clear}>{zh ? '重置' : 'Reset'}</button>}
        </div>
        {(error || catalog?.unavailable_sources.length || catalog?.unavailable_tools?.length) ? <p role="alert" className="mp-error">
          {error || (zh ? '部分来源暂时无法加载' : 'Some sources could not be loaded')} · <button onClick={() => setRevision(r => r + 1)}>{zh ? '重试' : 'Retry'}</button>
        </p> : null}
        <div className={'mp-grid' + (list ? ' px-list' : '')} aria-busy={loading}>
          {loading && !catalog && Array.from({ length: 6 }, (_, n) => <div key={n} className="mp-card mp-card-skeleton" aria-hidden="true"><span/><span/><span/></div>)}
          {groups.slice(activePage * pageSize, (activePage + 1) * pageSize).map(g => <CatalogCard key={g.key} group={g} zh={zh} open={chooseModel}/>)}
        </div>
        {!loading && !error && !groups.length && <div className="mp-empty">
          <ModelGlyph size={36}/>
          {mine && !hasFilters ? <><h2>{zh ? '从你的数据开始' : 'Start with your data'}</h2>
            <Link className="mp-button primary" to={'/' + lang + '/models/new'}>{zh ? '创建模型' : 'Create a model'}</Link></>
            : <><h2>{zh ? '没有匹配的工具或模型' : 'No matching tools or models'}</h2>
              <button className="mp-button" onClick={clear}>{zh ? '清空筛选' : 'Clear filters'}</button></>}
        </div>}
        {(groups.length > pageSize || batch > 0 || hasNext) && <div className="mp-pagination">
          <button disabled={loading || (!batch && !activePage)} onClick={() => turnPage(-1)}>← {zh ? '上一页' : 'Previous'}</button>
          {!batch && !hasNext && <span>{activePage + 1} / {Math.ceil(groups.length / pageSize)}</span>}
          <button disabled={loading || (!hasNext && (activePage + 1) * pageSize >= groups.length)} onClick={() => turnPage(1)}>{zh ? '下一页' : 'Next'} →</button>
        </div>}
      </section>
    </div>
    {selected && <Suspense fallback={<div className="mp-overlay"><section className="mp-drawer" role="dialog" aria-modal="true" aria-label={selected.name}><header><h2>{selected.name}</h2><button className="mp-close" aria-label={zh ? "关闭" : "Close"} onClick={closeModel}>×</button></header><p role="status">{zh ? "正在加载…" : "Loading…"}</p></section></div>}>{(selected.adapter === 'registered-tool' ? <RegisteredToolDrawer key={selected.id} tool={selected} onClose={closeModel}/> : <ModelDrawer key={familyKey(selected)} model={selected} variants={variants} onVariant={id => change({ model: id }, true)} onClose={closeModel} onUpdate={() => setRevision(r => r + 1)}/>)}</Suspense>}
  </div>;
}
