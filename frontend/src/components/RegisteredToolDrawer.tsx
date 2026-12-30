import { ModalDialog } from './ModalDialog';
import { inputLabel, outputLabel } from '../lib/plazaGroups';
import { unavailableLabel } from '../lib/capabilityAvailability';
import { useEffect, useState } from 'react';
import { useLang } from '../lib/i18n';
import { Dataset, Job, ModelCard, categoryNames, platform, post } from '../lib/modelPlatform';
import { DataUpload, JobProgress, ModelGlyph } from './ModelPlatformShared';

type FieldSchema = { type?: string; anyOf?: { type: string }[]; title?: string; default?: unknown; enum?: string[]; minimum?: number; maximum?: number };
const fieldNames: Record<string, [string, string]> = {
  max_content_length: ['Content length limit', '内容长度上限'],
  query: ['Search query', '检索内容'], max_results: ['Maximum results', '结果数量'], email: ['Email', '邮箱'],
  include_nonstandard: ['Include nonstandard residues', '包含非标准残基'], chain_id: ['Chain', '链'], structure_chain: ['Protein chain (optional)', '蛋白质链（可选）'],
};

function SourceStatus({ id, zh, onCheck }: { id: string; zh: boolean; onCheck: () => void }) {
  const sites = id === 'tool:query_hugging_face'
    ? [['https://huggingface.co/models', zh ? '浏览模型' : 'Browse models'],
       ['https://huggingface.co/datasets', zh ? '浏览数据集' : 'Browse datasets']]
    : id === 'tool:query_duckduckgo' ? [['https://duckduckgo.com/', zh ? '打开 DuckDuckGo' : 'Open DuckDuckGo']] : [];
  return <div className="mp-source-status">
    <p role="status">{zh ? '服务器暂时无法连接该来源。未提交作业。'
      : 'The server cannot reach this source right now. No job was submitted.'}</p>
    <div className="mp-actions">
      <button type="button" className="mp-button" onClick={onCheck}>{zh ? '重新检查' : 'Check again'}</button>
      {sites.map(([url, label]) => <a key={url} href={url} target="_blank" rel="noreferrer">
        {label} <span aria-hidden="true">↗</span>
      </a>)}
    </div>
    {!!sites.length && <p className="mp-muted">{zh ? '打开原站不会自动发送你的检索内容。'
      : 'These links open the original site without sending your query.'}</p>}
  </div>;
}

export function RegisteredToolDrawer({ tool: summary, onClose }: { tool: ModelCard; onClose: () => void }) {
  const { lang } = useLang(); const zh = lang === 'zh';
  const [tool, setTool] = useState(summary), [ready, setReady] = useState(false);
  const [datasets, setDatasets] = useState<Dataset[]>([]), [dataset, setDataset] = useState('');
  const [parameters, setParameters] = useState<Record<string, unknown>>({}), [sequence, setSequence] = useState('sequence');
  const [job, setJob] = useState<Job>(), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const [uploading, setUploading] = useState(false);
  const fields = (tool.contract?.properties || {}) as Record<string, FieldSchema>;
  const required = (tool.contract?.required || []) as string[];
  const active = !ready || busy || uploading || Boolean(job && ['queued', 'running'].includes(job.status));
  const blankQuery = required.includes('query') && !String(parameters.query ?? fields.query?.default ?? '').trim();
  const [attempt, setAttempt] = useState(0);
  const [loadError, setLoadError] = useState(false);
  useEffect(() => {
    const request = new AbortController();
    const { signal } = request;
    setLoadError(false);
    setReady(false);
    async function load() {
      const detail = await platform<ModelCard>('/tools/' + encodeURIComponent(summary.id), { signal });
      if (signal.aborted) return;
      if (detail?.id !== summary.id) throw new Error('Invalid tool details.');
      setTool(detail);
      if (!detail.standalone && detail.available !== false) {
        const data = await platform<Dataset[]>('/datasets', { signal });
        if (signal.aborted) return;
        if (!Array.isArray(data)) throw new Error('Invalid dataset list.');
        setDatasets(data);
      }
      setReady(true);
    }
    void load().catch(() => {
      if (!signal.aborted) setLoadError(true);
    });
    return () => request.abort();
  }, [summary.id, attempt]);
  async function run() {
    if (active || blankQuery || tool.available === false || (!tool.standalone && !dataset)) return;
    setBusy(true); setError('');
    try {
      setJob(await post<Job>('/tools/run', { tool_id: tool.id, dataset_id: dataset || undefined, config: { parameters, sequence_column: sequence } }));
    } catch (e) {
      if (e instanceof Error && 'searchUnavailable' in e && e.searchUnavailable) {
        setTool({ ...tool, available: false, disabled_reason: 'source_unreachable' });
      } else {
        setError((e as Error).message);
      }
    } finally { setBusy(false); }
  }
  return <ModalDialog className="mp-overlay" labelledBy="tool-detail-title" onDismiss={onClose}>
    <section className="mp-drawer">
      <header><span className="mp-eyebrow">{categoryNames[tool.category]?.[zh ? 1 : 0]}</span><button autoFocus className="mp-close" aria-label={zh ? '关闭' : 'Close'} onClick={onClose}>×</button></header>
      <div className="mp-detail-heading"><ModelGlyph kind={tool.category} size={24}/><h2 id="tool-detail-title">{tool.name}</h2></div>
      {tool.description !== tool.name && <p className="mp-muted">{tool.description}</p>}
      <div className="px-io"><span>{inputLabel(tool, zh)}</span> → <strong>{outputLabel(tool, zh)}</strong></div>
      {loadError ? <div className="mp-actions">
        <p role="alert" className="mp-error">{zh ? '暂时无法加载工具或数据集。' : 'Could not load the tool or its datasets.'}</p>
        <button type="button" className="mp-button" onClick={() => setAttempt(n => n + 1)}>{zh ? '重试' : 'Try again'}</button>
      </div> : !ready ? <p role="status">{zh ? '正在加载…' : 'Loading…'}</p>
        : tool.available === false && tool.disabled_reason === 'source_unreachable'
          ? <SourceStatus id={tool.id} zh={zh} onCheck={() => setAttempt(n => n + 1)} />
          : tool.available === false ? <p role="status">{unavailableLabel(tool,zh)}</p> : <form onSubmit={e => { e.preventDefault(); void run(); }}>
        {!tool.standalone && <><h3>{zh ? '输入数据' : 'Input data'}</h3>
          <label className="mp-field">{zh ? '数据集' : 'Dataset'}<select required disabled={active} value={dataset} onChange={e => setDataset(e.target.value)}>
            <option value="">{zh ? '选择数据集' : 'Choose a dataset'}</option>
            {datasets.filter(d => d.kind === tool.input_kind).map(d => <option key={d.id} value={d.id}>{d.name} · {d.count}</option>)}
          </select></label><DataUpload compact selection={dataset || null} disabled={active} onBusyChange={pending => { setUploading(pending); if (pending) setDataset(''); }} onUpload={d => {
            if (d.kind !== tool.input_kind) { setError(zh ? '请选择与工具匹配的数据类型。' : 'Choose data that matches this tool.'); return; }
            setDatasets(v => [d, ...v]); setDataset(d.id); setError('');
          }}/>
          {tool.input_kind === 'table' && <label className="mp-field">{zh ? '序列列名' : 'Sequence column'}<input required disabled={active} value={sequence} onChange={e => setSequence(e.target.value)}/></label>}
        </>}
        {Object.entries(fields).map(([key, schema]) => {
          const type = schema.type || schema.anyOf?.find(s => s.type !== 'null')?.type;
          const value = parameters[key] ?? schema.default ?? '';
          const update = (v: unknown) => setParameters(p => ({ ...p, [key]: v }));
          return <label className="mp-field" key={key}>{fieldNames[key]?.[zh ? 1 : 0] || schema.title || key}{required.includes(key) ? ' *' : ''}
            {schema.enum ? <select disabled={active} value={String(value)} onChange={e => update(e.target.value)}>{schema.enum.map(v => <option key={v} value={v}>{v}</option>)}</select>
              : type === 'boolean' ? <select disabled={active} value={String(Boolean(value))} onChange={e => update(e.target.value === 'true')}><option value="false">{zh ? '否' : 'No'}</option><option value="true">{zh ? '是' : 'Yes'}</option></select>
              : <input required={required.includes(key)} disabled={active} type={type === 'integer' || type === 'number' ? 'number' : 'text'} step={type === 'number' ? 'any' : undefined} min={schema.minimum} max={schema.maximum} value={String(value)} onChange={e => update(type === 'integer' || type === 'number' ? (e.target.value === '' ? undefined : Number(e.target.value)) : e.target.value)}/>}
          </label>;
        })}
        <div className="mp-actions"><button type="submit" className="mp-button primary" disabled={active || blankQuery || (!tool.standalone && !dataset)}>{zh ? '运行工具' : 'Run tool'}</button></div>
      </form>}
      {error && <p role="alert" className="mp-error">{error}</p>}
      {job && <JobProgress key={job.id} initial={job} onChange={setJob} onLeaveJob={() => setJob(undefined)}/>}
    </section>
  </ModalDialog>;
}
