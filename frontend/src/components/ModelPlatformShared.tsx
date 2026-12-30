import { jobStatusMessage } from '../lib/jobStatusMessage';
import { watchJob } from '../lib/jobProgress';
import { ADMETResults } from './ADMETResults';
import { useEffect, useRef, useState } from 'react';
import { JobNumber } from './JobNumber';
import { QueueState } from './QueueState';
import { Link } from 'react-router-dom';
import { useLang } from '../lib/i18n';
import { Dataset, Job, platform, post, uploadDataset } from '../lib/modelPlatform';
import { downloadJobFile, type JobFile } from '../lib/jobDownload';
import { notifyJobs } from '../lib/jobUpdates';

function ModelSymbol({ kind }: { kind: string }) {
  switch (kind) {
    case 'data':
    case 'processing':
      return <><ellipse cx="16" cy="7" rx="10" ry="4"/><path d="M6 7v17c0 6 20 6 20 0V7M6 15c0 6 20 6 20 0"/></>;
    case 'output':
      return <><rect x="5" y="3" width="22" height="26" rx="1"/><path d="M10 10h12M10 16h12M10 22h7"/></>;
    case 'admet':
    case 'molecular_admet':
    case 'docking':
      return <><path d="m16 3 11 6v14l-11 6-11-6V9Z M16 3v10l11 10M16 13 5 23"/><circle cx="16" cy="13" r="3"/></>;
    case 'design':
      return <path d="m6 24 3-8L23 2l7 7-14 14-10 3Z M19 6l7 7M9 16l7 7"/>;
    case 'discovery':
    case 'search':
      return <><circle cx="14" cy="13" r="9"/><path d="m21 20 8 9M10 13h8M14 9v8"/></>;
    case 'foundation':
      return <path d="m2 10 14-7 14 7-14 7ZM3 16l13 7 13-7M3 22l13 7 13-7"/>;
    case 'properties':
      return <path d="M3 25h26M7 21V11h4v10m3 0V5h4v16m3 0v-7h4v7"/>;
    case 'custom':
      return <path d="M4 8h5m6 0h13M4 16h15m6 0h3M4 24h8m6 0h10M9 5h6v6H9zM19 13h6v6h-6zM12 21h6v6h-6z"/>;
    case 'function':
      return <path d="M3 16h6l4-10 6 20 4-10h6"/>;
    case 'residue':
      return <><path d="M3 13h6v6H3zm20 0h6v6h-6zM12 8h8m-8 16h8"/><path fill="currentColor" d="M13 13h6v6h-6Z"/></>;
    default:
      return <><path d="M7 3c0 11 18 15 18 26M25 3C25 14 7 18 7 29M8 7h16M11 12h10M11 21h10M8 26h16"/><circle cx="16" cy="16.5" r="2"/></>;
  }
}

export function ModelGlyph({ kind = 'function', size = 25 }: { kind?: string; size?: number }) {
  return <svg width={size} height={size} viewBox="0 0 32 32" fill="none" stroke="currentColor"
    strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <ModelSymbol kind={kind}/>
  </svg>;
}

export function DataUpload({ onUpload, onBusyChange, selection, compact = false, disabled = false, accept = ".csv,.tsv,.json,.fasta,.fa,.faa,.pdb,.pdbqt,.sdf,.mol", formats = "CSV · TSV · JSON · FASTA · PDB · PDBQT · SDF" }: { onUpload: (d: Dataset) => void; onBusyChange: (busy: boolean) => void; selection: string | null; compact?: boolean; disabled?: boolean; accept?: string; formats?: string }) {
  const { lang } = useLang(); const zh = lang === 'zh'; const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false), [error, setError] = useState(''), [over, setOver] = useState(false);
  useEffect(() => { if (selection !== null) setError(''); }, [selection]);
  async function upload(file?: File) {
    if (!file || disabled || busy) return;
    if (input.current) input.current.value = '';
    setError('');
    setBusy(true);
    onBusyChange(true);
    try {
      if (!accept.split(',').some(ext => file.name.toLowerCase().endsWith(ext))) {
        setError(zh ? `请选择 ${formats} 文件。` : `Choose a ${formats} file.`);
        return;
      }
      onUpload(await uploadDataset(file));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
      onBusyChange(false);
    }
  }
  return <div><button type="button" className={`mp-upload ${compact ? 'compact' : ''} ${over ? 'over' : ''}`} disabled={busy || disabled} onClick={() => input.current?.click()} onDragOver={e => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)} onDrop={e => { e.preventDefault(); setOver(false); if (!busy && !disabled) void upload(e.dataTransfer.files[0]); }}>
    <ModelGlyph kind="data"/><strong>{busy ? (zh ? '正在上传…' : 'Uploading…') : zh ? '拖入数据，或选择文件' : 'Drop your data, or choose a file'}</strong><span>{formats}</span>
  </button><input ref={input} hidden type="file" accept={accept} disabled={disabled || busy} onChange={e => void upload(e.target.files?.[0])}/>{error && <p role="alert" className="mp-error">{error}</p>}</div>;
}

export function ResultTable({ rows, inputColumns = [] }: { rows: Record<string, unknown>[]; inputColumns?: string[] }) {
  if (!rows.length) return null;
  const all = Array.from(new Set(rows.flatMap(r => Object.keys(r))));
  const identifiers = all.filter(c => inputColumns.includes(c) && /^(name|id|sample|sample_id|protein_id|sequence_id|accession)$/i.test(c));
  const columns = [...identifiers, ...all.filter(c => !inputColumns.includes(c)), ...all.filter(c => inputColumns.includes(c) && !identifiers.includes(c))];
  return <div className="mp-table-scroll" tabIndex={0}><table><thead><tr>{columns.map(c => <th key={c}>{c}</th>)}</tr></thead><tbody>{rows.map((r, i) => <tr key={i}>{columns.map(c => <td key={c} title={typeof r[c] === 'object' ? JSON.stringify(r[c]) : String(r[c] ?? '')}>{typeof r[c] === 'object' ? JSON.stringify(r[c]) : typeof r[c] === 'number' ? Number((r[c] as number).toPrecision(6)) : String(r[c] ?? '')}</td>)}</tr>)}</tbody></table></div>;
}

export function JobProgress({ initial, onChange, inputColumns, showControls = true, onLeaveJob }: { initial: Job; onLeaveJob?: () => void; onChange?: (j: Job) => void; inputColumns?: string[]; showControls?: boolean }) {
  const [job, setJob] = useState(initial), [error, setError] = useState('');
  const [downloading, setDownloading] = useState(false);
  const [downloadError, setDownloadError] = useState('');
  const [changing,setChanging]=useState(false);
  useEffect(()=>setJob(initial),[initial.id]);
  const resultPath = job.result?.download || '/api/model-platform/jobs/' + encodeURIComponent(job.id) + '/result';
  async function download(format: JobFile) {
    const result = job.result;
    const path = format === 'zip' ? result?.artifacts_download : resultPath;
    if (downloading || !result || !path) return;
    setDownloading(true);
    setDownloadError('');
    try {
      await downloadJobFile(path, format, result.rows);
    } catch (e) {
      setDownloadError((e as Error).message);
    } finally {
      setDownloading(false);
    }
  }
  const [unavailable, setUnavailable] = useState(false);
  const monitor = useRef<ReturnType<typeof watchJob> | undefined>(undefined);
  const callback = useRef(onChange); callback.current = onChange;
  const { lang } = useLang(); const zh = lang === 'zh';
  async function control(action: 'cancel' | 'retry') {
    const active = monitor.current;
    if (!active || changing) return;
    active.pause();
    setChanging(true);
    setError('');
    try {
      const next = await post<Job>('/jobs/' + job.id + '/' + action, {});
      if (monitor.current === active) active.apply(next);
    } catch (e) {
      if (monitor.current !== active) return;
      setError((e as Error).message);
      if (action === 'cancel') void active.resume();
    } finally {
      if (monitor.current === active) setChanging(false);
    }
  }
  useEffect(() => {
    setError('');
    setChanging(false);
    setUnavailable(false);
    setDownloadError('');
    let lastStatus = job.status;
    const current = watchJob({
      read: signal => platform<Job>('/jobs/' + job.id, { signal }),
      update: next => {
        setJob(next);
        callback.current?.(next);
        setError('');
        setUnavailable(false);
        if (next.status !== lastStatus && next.id === job.id) notifyJobs('platform', next);
        lastStatus = next.status;
      },
      error: (message, permanent) => { setError(message); setUnavailable(permanent); },
    });
    monitor.current = current;
    return () => { monitor.current = undefined; current.stop(); };
  }, [job.id]);
  async function recheck() {
    const active = monitor.current;
    if (!active || changing) return;
    setChanging(true);
    try {
      // This only reads the existing job. Never repeat a POST on a polling failure.
      await active.resume();
    } finally {
      if (monitor.current === active) setChanging(false);
    }
  }
  if (unavailable) return <section className="mp-job">
    <JobNumber number={job.job_number}/>
    <p role="alert" className="mp-error">{error}</p>
    <p className="mp-muted">{zh ? '无法确认任务状态。原任务可能仍在运行。' : 'Status unknown. The original job may still be running.'}</p>
    <div className="mp-actions">
      <button type="button" className="mp-button" disabled={changing} onClick={() => void recheck()}>
        {zh ? '重新查询状态' : 'Check status again'}
      </button>
      {onLeaveJob && <button type="button" className="mp-button" disabled={changing} onClick={onLeaveJob}>
        {zh ? '返回表单' : 'Back to form'}
      </button>}
    </div>
  </section>;
  return <section className="mp-job" aria-live="polite"><div className="mp-section-heading"><strong>{job.status === 'completed' ? (zh ? '已完成' : 'Completed') : job.status === 'cancelled' || job.status === 'failed' || job.status === 'interrupted' ? (zh ? '未完成' : 'Run stopped') : job.status === 'queued' ? (zh ? '排队中' : 'Queued') : (zh ? '正在运行' : 'Running')}</strong><span>{job.progress}%</span></div>
    <JobNumber number={job.job_number}/>{['queued','running'].includes(job.status) && <QueueState queue={job.queue}/>}<progress max="100" value={job.progress} aria-label={zh ? '运行进度' : 'Run progress'}/>{job.message && job.status !== 'queued' && !['Running','Completed','Cancelled'].includes(job.message) && <p className={job.status === 'failed' ? 'mp-error' : 'mp-muted'}>{jobStatusMessage(job.status, job.message, zh)}</p>}
    {showControls && <div className="mp-job-controls">{['queued','running'].includes(job.status) && <button className="mp-button" disabled={changing||Boolean(job.queue?.cancel_requested)} onClick={()=>void control('cancel')}>{zh?'取消任务':'Cancel task'}</button>}{['failed','interrupted','cancelled'].includes(job.status) && <button className="mp-button" disabled={changing} onClick={()=>void control('retry')}>{zh?'重试':'Retry'}</button>}</div>}
    {error && <p role="alert" className="mp-error">{error}</p>}
    {job.result?.model?.metrics && <div className="mp-metrics">{Object.entries(job.result.model.metrics).map(([k,v]) => <div key={k}><span>{k}</span><strong>{v.toFixed(4)}</strong></div>)}</div>}
    {!!job.result?.models?.length && <div className="mp-trained-models">{job.result.models.map(m => <div key={m.id}><strong>{m.name}</strong><span>{zh ? '已保存 · 仅自己' : 'Saved · Private'}</span>{m.metrics && <div className="mp-metrics">{Object.entries(m.metrics).map(([k,v]) => <div key={k}><span>{k}</span><strong>{v.toFixed(4)}</strong></div>)}</div>}<Link className="mp-text-link" to={`/${lang}/models?view=mine`}>{zh ? '在我的模型中查看' : 'View in My models'} →</Link></div>)}</div>}
    {job.result && <>
      {job.kind === 'tool' && job.result.rows === 0 && <p className="mp-muted" role="status">
        {zh ? '没有匹配的记录。' : 'No matching records.'}
      </p>}
      {job.result.metadata && 'partial' in job.result.metadata && job.result.metadata.partial &&
        <p className="mp-muted" role="status">{zh ? '仅返回了部分结果。下载文件包含已获取的记录。'
          : 'Partial results. The download contains the records returned so far.'}</p>}
      {job.result.metadata?.engine === 'ADMET-AI'
        ? <ADMETResults rows={job.result.preview || []} metadata={job.result.metadata} zh={zh}/>
        : <ResultTable rows={job.result.preview || []} inputColumns={inputColumns}/>}
      <div className="mp-result-downloads" aria-busy={downloading}>
        {job.result.artifacts_download && <a className="mp-button" href={job.result.artifacts_download} download
          onClick={e => { e.preventDefault(); void download('zip'); }}>
          {job.result.metadata?.engine === 'ADMET-AI'
            ? (zh ? '下载预测与指标说明' : 'Download predictions & endpoint details')
            : (zh ? '下载结构与序列' : 'Download structures & sequences')}
        </a>}
        {job.result.rows > 0 && <button type="button" className="mp-button" disabled={downloading} onClick={() => void download('csv')}>
          {zh ? '下载 CSV' : 'Download CSV'}
        </button>}
        <a className="mp-text-link" href={resultPath} download onClick={e => { e.preventDefault(); void download('json'); }}>
          {job.kind === 'train' && !job.result.rows
            ? (zh ? '下载训练报告' : 'Download training report')
            : (zh ? `JSON · ${job.result.rows} 行` : `JSON · ${job.result.rows} ${job.result.rows === 1 ? 'row' : 'rows'}`)} ↗
        </a>
        {downloading && <span role="status">{zh ? '正在准备…' : 'Preparing…'}</span>}
      </div>
      {downloadError && <p role="alert" className="mp-error">{downloadError}</p>}
    </>}
  </section>;
}
