import { ModalDialog } from './ModalDialog';
import { isFactoryKcat } from '../lib/modelProvenance';
import { isUtility } from '../lib/platformCoverage';
import { inputLabel, outputLabel } from '../lib/plazaGroups';
import { publicationEmail } from '../lib/publicationEmail';
import { ComputeAllowance } from './ComputeAllowance';
import { unavailableLabel } from '../lib/capabilityAvailability';
import { ModelExtraInputs } from './ModelExtraInputs';
import { ModelParameters } from "./ModelParameters";
import { modelWorkspaceRoute } from '../lib/modelPlazaNavigation';
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useLang } from '../lib/i18n';
import { Dataset, Job, ModelCard, platform, post, sourceNames, modelTypeNames, uploadDataset } from '../lib/modelPlatform';
import { parseProteinInput, sequenceColumn } from '../lib/biologicalInputs';
import { DataUpload, JobProgress, ModelGlyph, ResultTable } from './ModelPlatformShared';

export function ModelPredictionDrawer({ model, variants = [], onVariant, onClose }: { model: ModelCard; variants?: ModelCard[]; onVariant?: (id: string) => void; onClose: () => void; onUpdate: () => void }) {
  const { lang } = useLang(); const zh = lang === 'zh';
  const [detail, setDetail] = useState(model), [datasets, setDatasets] = useState<Dataset[]>([]);
  const [dataset, setDataset] = useState(''), [sequence, setSequence] = useState(''), [mapping, setMapping] = useState('{}');
  const [mode, setMode] = useState('sequence'), [text, setText] = useState('');
  const [job, setJob] = useState<Job>(), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [inputColumns, setInputColumns] = useState<string[]>([]);
  const [ready, setReady] = useState(false);
  const [extraInputs,setExtraInputs]=useState<Record<string,unknown>>({});
  const [parameters, setParameters] = useState<Record<string,unknown>>({});
  useEffect(() => {
    let alive = true;
    setReady(false);
    setDetail(model);
    setJob(undefined);
    setParameters({});
    setExtraInputs({});
    setError('');
    void platform<ModelCard>('/models/' + encodeURIComponent(model.id)).then(m => { if (alive) { setDetail(m); setReady(true); } }).catch(e => { if (alive) setError(e.message); });
    return () => { alive = false; };
  }, [model.id]);
  useEffect(() => {
    let alive = true;
    void platform<Dataset[]>('/datasets').then(d => { if (alive) setDatasets(d); }).catch(e => { if (alive) setError(e.message); });
    return () => { alive = false; };
  }, []);
  const molecular = detail.adapter === 'external:admet_ai';
  const parseInput = (value:string) => molecular ? value.split(/\r?\n/).map(v=>v.trim()).filter(Boolean).map((smiles,i)=>({id:String(i+1),smiles})) : parseProteinInput(value, detail.sequence_column || 'sequence', zh);
  const canPaste = ready && detail.input_kind === 'table' && (
    ['external:admet_ai','descriptors', 'function', 'residue', 'evolution', 'checkpoint'].includes(detail.adapter) ||
    (detail.adapter === 'personal' && !!detail.sequence_column && !detail.features?.length));
  const paste = canPaste && mode === 'sequence';
  const selectedData = datasets.find(d => d.id === dataset);
  const needsSequence = !molecular && detail.input_kind === 'table' && detail.adapter !== 'personal';
  const requiredColumns = detail.adapter === 'personal' ? [...(detail.features || []), ...(detail.sequence_column ? [detail.sequence_column] : [])] : [];
  const missing = selectedData ? requiredColumns.filter(c => !selectedData.columns.includes(c)) : [];
  const active = Boolean(job && ['running', 'queued'].includes(job.status));
  let parsed: Record<string, string>[] = [], inputError = '';
  if (paste && text.trim()) { try { parsed = parseInput(text); } catch (e) { inputError = (e as Error).message; } }
  function choose(d: Dataset) { if(molecular && d.kind==='table')setParameters(v=>({...v,smiles_column:d.columns.find(c=>c.toLowerCase()==='smiles') || d.columns[0]})); setDataset(d.id); setSequence(sequenceColumn(d)); setError(''); }
  async function run() {
    if (!ready || detail.id !== model.id || detail.available === false || !valid || busy || active || uploading) return;
    setBusy(true); setError('');
    try {
      const columns = JSON.parse(mapping);
      let id = dataset;
      setInputColumns(selectedData?.columns || []);
      if (paste) {
        const rows = parseInput(text);
        const d = await uploadDataset(new File([JSON.stringify(rows)], molecular ? 'molecules.json' : 'protein-sequences.json', { type: 'application/json' }));
        setInputColumns(d.columns);
        setDatasets(ds => [d, ...ds]); choose(d); id = d.id;
      }
      setJob(await post<Job>('/predict', { model_id: model.id, dataset_id: id, config: { sequence_column: paste ? (detail.sequence_column || 'sequence') : sequence, columns, parameters: molecular && paste ? {...parameters,smiles_column:'smiles'} : parameters, ...extraInputs } }));
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  const extraValid = (detail.extra_inputs || []).every(input => extraInputs[input.key] || (!input.required && extraInputs[input.key] !== null));
  const valid = extraValid && (paste ? parsed.length > 0 : !!selectedData && missing.length === 0 && (!needsSequence || !!sequence));
  const utility = isUtility(detail);
  const repeatedBackbone = new Set(variants.map(v => v.backbone?.name)).size < variants.length;
  return <ModalDialog className="mp-overlay" labelledBy="model-detail-title" onDismiss={onClose}>
    <section className="mp-drawer">
      <header><span className="mp-eyebrow">{sourceNames[model.source]?.[zh ? 1 : 0]}</span><button autoFocus className="mp-close" aria-label={zh ? '关闭' : 'Close'} onClick={onClose}>×</button></header>
      <div className="mp-detail-heading"><ModelGlyph kind={model.category} size={24}/><h2 id="model-detail-title">{model.name}</h2></div>
      <p className="mp-muted">{model.description}</p>
      <div className="px-io"><span>{inputLabel(detail, zh)}</span> → <strong>{outputLabel(detail, zh)}</strong></div>
      {variants.length > 1 && <label className="mp-field px-backbone">{repeatedBackbone ? (zh ? '模型版本' : 'Model variant') : (zh ? '骨干模型' : 'Backbone')}
        <select value={model.id} disabled={busy || active || uploading} onChange={e => onVariant?.(e.target.value)}>
          {variants.map((v, i) => <option key={v.id} value={v.id} disabled={v.available === false}>
            {v.backbone?.name || v.name}{repeatedBackbone ? ` · ${i + 1} · ${v.version || v.name}` : ''}{v.available === false ? ' · ' + unavailableLabel(v, zh) : ''}
          </option>)}
        </select>
      </label>}
      {isFactoryKcat(detail) && <p className="mp-muted mp-model-source">
        {zh
          ? "本版本使用 DLKcat 数据集训练，基于所选的蛋白质语言模型估计周转数。原论文的方法还需要底物结构。"
          : "This Factory model uses the selected protein language model to estimate turnover. It was trained on the DLKcat dataset. The published method also uses substrate structure."}{" "}
        <a href="https://doi.org/10.1038/s41929-022-00798-z" target="_blank" rel="noreferrer">
          {zh ? "原始研究" : "Original study"} ↗
        </a>
      </p>}
      <ComputeAllowance only="prediction"/>
      {detail.model_type && <details className="mp-details px-lineage">
        <summary>{utility ? (zh ? '工具信息' : 'Tool information') : (zh ? '模型信息' : 'Model information')}</summary>
        <dl className="mp-model-lineage">
        <div><dt>{utility ? (zh ? '类型' : 'Type') : (zh ? '模型类型' : 'Model type')}</dt><dd>{modelTypeNames[detail.model_type]?.[zh ? 1 : 0]}</dd></div>
        {detail.backbone?.name && <div><dt>{zh ? '基础模型' : 'Backbone'}</dt><dd>{detail.backbone.name}</dd></div>}
        {detail.training_dataset && <div><dt>{zh ? '训练数据' : 'Training data'}</dt><dd>{detail.training_dataset}</dd></div>}
        {detail.training_method && <div><dt>{zh ? '训练方法' : 'Training method'}</dt><dd>{detail.training_method}</dd></div>}
        {detail.version && <div><dt>{zh ? '目录版本' : 'Catalog version'}</dt><dd>{detail.version}</dd></div>}
        {detail.artifact && /^[a-f\d]{64}$/i.test(detail.artifact.sha256) && <div>
          <dt>{zh ? '文件 SHA-256' : 'File SHA-256'}</dt>
          <dd style={{ overflowWrap: 'anywhere' }}><code>{detail.artifact.sha256}</code></dd>
        </div>}
      </dl></details>}
      {detail.target && <p><strong>{utility ? (zh ? '输出' : 'Output') : (zh ? '预测性质' : 'Predicts')}:</strong> {detail.target}</p>}
      {detail.available === false ? <button className="mp-button" disabled>{unavailableLabel(detail,zh)}</button> : !detail.predictable ? <Link className="mp-button primary" to={`/${lang}${modelWorkspaceRoute(model)}`}>{zh ? '打开模型工作台' : 'Open model workspace'} ↗</Link> : <>
        <h3>{detail.extra_inputs?.length ? (zh?'蛋白受体':'Protein receptor') : (zh ? '输入数据' : 'Input data')}</h3>
        <fieldset className="mp-input-fields" disabled={busy || active || uploading || !ready}>
          {canPaste && <div className="mp-tabs mp-input-tabs"><button type="button" aria-pressed={paste} className={paste ? 'active' : ''} onClick={() => setMode('sequence')}>{molecular ? (zh?'粘贴 SMILES':'Paste SMILES') : (zh ? '粘贴序列' : 'Paste sequence')}</button><button type="button" aria-pressed={!paste} className={!paste ? 'active' : ''} onClick={() => setMode('file')}>{zh ? '使用文件' : 'Use a file'}</button></div>}
          {paste ? <label className="mp-field">{molecular ? (zh?'每行一个分子 SMILES':'One molecule SMILES per line') : (zh ? '蛋白序列或 FASTA' : 'Protein sequence or FASTA')}<textarea className="mp-sequence-input" value={text} onChange={e => setText(e.target.value)} rows={6} placeholder={molecular ? 'CC(=O)Oc1ccccc1C(=O)O' : '>protein_1\nMKTAYIAKQRQISFVKSHFSRQLEERLGLIEVQANL'}/>{inputError ? <span className="mp-error" role="alert">{inputError}</span> : parsed.length > 0 ? <span className="mp-muted">{parsed.length} {molecular ? (zh?'个分子':'molecules') : (zh ? '条蛋白序列' : 'protein sequences')}</span> : null}</label> : <>
            <DataUpload compact selection={dataset || null} onBusyChange={pending => { setUploading(pending); if (pending) setDataset(''); }} disabled={busy || active || uploading || !ready} accept={detail.input_accept || (detail.input_kind === 'structure' ? '.pdb' : canPaste ? '.csv,.tsv,.json,.fasta,.fa,.faa' : '.csv,.tsv,.json')} formats={detail.input_accept ? detail.input_accept.split(',').map(x=>x.replace('.','').toUpperCase()).join(' · ') : detail.input_kind === 'structure' ? 'PDB' : canPaste ? 'CSV · TSV · JSON · FASTA' : 'CSV · TSV · JSON'} onUpload={d => { setDatasets(ds => [d, ...ds]); choose(d); }}/>
            {!!datasets.filter(d => (detail.accepted_input_kinds || [model.input_kind]).includes(d.kind) && (!detail.input_accept || detail.input_accept.split(',').some(ext=>d.name.toLowerCase().endsWith(ext)))).length && <label className="mp-field">{zh ? '或选择已上传数据' : 'Or choose uploaded data'}<select value={dataset} onChange={e => { const d = datasets.find(x => x.id === e.target.value); if (d) choose(d); else setDataset(''); }}><option value="">{zh ? '选择数据' : 'Choose data'}</option>{datasets.filter(d => (detail.accepted_input_kinds || [model.input_kind]).includes(d.kind) && (!detail.input_accept || detail.input_accept.split(',').some(ext=>d.name.toLowerCase().endsWith(ext)))).map(d => <option key={d.id} value={d.id}>{d.name}{d.kind==='table' ? ` · ${d.count}` : ''}</option>)}</select></label>}
            {selectedData && <><p className="mp-muted">{selectedData.name}{selectedData.kind==='table' ? ` · ${selectedData.count} ${zh?'行':'rows'}` : ''}</p>{molecular && selectedData.kind==='table' && <label className="mp-field">{zh?'SMILES 所在列':'SMILES column'}<select value={String(parameters.smiles_column || 'smiles')} onChange={e=>setParameters(v=>({...v,smiles_column:e.target.value}))}>{selectedData.columns.map(c=><option key={c}>{c}</option>)}</select></label>}{needsSequence && <label className="mp-field">{zh ? '蛋白序列所在列' : 'Protein sequence column'}<select value={sequence} onChange={e => setSequence(e.target.value)}><option value="">{zh ? '选择序列列' : 'Select sequence column'}</option>{selectedData.columns.map(c => <option key={c}>{c}</option>)}</select></label>}<details className="mp-details"><summary>{zh ? '预览数据' : 'Preview data'}</summary><ResultTable rows={selectedData.preview}/></details></>}
            {missing.length > 0 && <p className="mp-error" role="alert">{zh ? '数据中缺少这些输入列：' : 'Required columns missing: '}{missing.join(', ')}</p>}
            {!selectedData && requiredColumns.length > 0 && <p className="mp-muted">{zh ? '需要包含：' : 'Include columns: '}{requiredColumns.join(', ')}</p>}
            {detail.adapter === 'personal' && <details className="mp-details"><summary>{zh ? '匹配输入列' : 'Match input columns'}</summary><p className="mp-muted">{zh ? '同名列自动匹配；名称不同时可在此指定。' : 'Matching names are used automatically. Map different names here.'}</p><label className="mp-field">{zh ? '参数名 → 数据列名' : 'Input → column'}<textarea value={mapping} onChange={e => setMapping(e.target.value)} rows={3}/></label></details>}
          </>}
          <ModelExtraInputs model={detail} datasets={datasets} config={extraInputs} onBusyChange={setUploading} onChange={(key, value) => setExtraInputs(current => ({...current, [key]: value}))} onUpload={d=>setDatasets(ds=>[d,...ds])} disabled={busy || active || uploading || !ready} zh={zh}/>
          <ModelParameters key={model.id} schema={molecular && detail.parameter_schema ? {...detail.parameter_schema,properties:Object.fromEntries(Object.entries(detail.parameter_schema.properties || {}).filter(([k])=>k!=='smiles_column'))} : detail.parameter_schema} values={parameters} onChange={setParameters} disabled={busy || active || uploading || !ready} zh={zh}/>
        </fieldset>
        <div className="mp-actions"><button className="mp-button primary" disabled={!ready || detail.id !== model.id || !valid || busy || active || uploading} onClick={() => void run()}>{job?.status === 'queued' ? (zh ? '排队中…' : 'Queued…') : active ? (zh ? '正在运行…' : 'Running…') : utility ? (zh ? '运行工具' : 'Run tool') : (zh ? '开始预测' : 'Run prediction')}</button></div>
      </>}
      {error && <p className="mp-error" role="alert">{error}</p>}
      {job && <JobProgress key={job.id} initial={job} onChange={setJob} inputColumns={inputColumns}/>}
      {(detail.contract || detail.metrics) && <details className="mp-details"><summary>{utility ? (zh ? '工具说明' : 'Tool details') : (zh ? '模型信息与验证结果' : 'Model details & validation')}</summary>{detail.metrics && <div className="mp-metrics">{Object.entries(detail.metrics).map(([k,v]) => <div key={k}><span>{k}</span><strong>{v.toFixed(4)}</strong></div>)}</div>}{detail.contract && <pre className="mp-contract">{JSON.stringify(detail.contract, null, 2)}</pre>}</details>}
      {detail.author_email && <p className="mp-muted">{zh ? '作者邮箱' : 'Author email'}: <a href={'mailto:' + encodeURIComponent(detail.author_email)}>{detail.author_email}</a></p>}
      {detail.owned && <div className="mp-visibility"><span>{detail.visibility === 'public' ? (zh ? '已上架' : 'Published') : (zh ? '私有模型' : 'Private model')}</span><a href={publicationEmail(detail.name, detail.id)}>{zh ? '邮件申请上架' : 'Request publication by email'}</a></div>}
    </section>
  </ModalDialog>;
}
