import asyncio
import json
import os
import re
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List

import pandas as pd
from fastapi import APIRouter, File, HTTPException, Query, UploadFile, Request, Response, Depends
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field
from starlette.concurrency import iterate_in_threadpool, run_in_threadpool
from backend.web_v2.custom_model_arguments import ModelArguments, build_exec_cmd as _build_exec_cmd
from backend.web_v2.custom_model_inputs import DatasetInputs, preview_dataset
from backend.web_v2.job_access import browser_owner, custom_request_scope, guard_artifact
from backend.web_v2.job_records import JobRecords, page_jobs
from backend.web_v2.training_progress import TrainingProgress, parse_training_line
from backend.web_v2.sse_events import encode_event

from mcp_tools.tools.runtime_tool_policy import assert_local_feature, is_online_mode
from mcp_tools.common.command import preview_command, preview_eval_command, preview_predict_command
from mcp_tools.common.common_utils import (
    build_run_id_utc,
    create_run_manifest,
    ensure_within_roots,
    get_web_v2_area_dir,
    get_web_v2_root_dir,
    make_web_v2_upload_name,
    redact_path_text,
    resolve_web_v2_client_path,
    to_project_relative_path,
    to_web_v2_public_path,
)


ONLINE_TRAINING_MODEL = "facebook/esm2_t6_8M_UR50D"


def _require_training_model(args: Dict[str, Any]) -> None:
    if is_online_mode() and args.get("plm_model") != ONLINE_TRAINING_MODEL:
        raise HTTPException(403, "Online training supports ESM2-8M only.")
    initial = args.get("initial_model_path")
    if initial:
        config = _load_model_config(str(initial))
        backbone = config.get("plm_model")
        if (is_online_mode() and backbone != ONLINE_TRAINING_MODEL) or (backbone and backbone != args.get("plm_model")):
            raise HTTPException(400, "Choose a checkpoint with the same protein model. Online training requires ESM2-8M.")


def _require_local_custom_model(feature: str) -> None:
    try:
        assert_local_feature(feature)
    except RuntimeError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


router = APIRouter(dependencies=[Depends(custom_request_scope)], prefix="/api/custom-model", tags=["custom-model-v2"])

_CONSTANT_PATH = Path(__file__).resolve().parents[2] / "src" / "constant.json"
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
_CUSTOM_MODEL_UPLOAD_DIR = get_web_v2_area_dir("uploads", tool="custom_model")
_CUSTOM_MODEL_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
_WEB_V2_ROOT = get_web_v2_root_dir().resolve()
_WEB_V2_RESULTS_ROOT = get_web_v2_area_dir("results")
_ALLOWED_FILE_ROOTS = [
    _PROJECT_ROOT.resolve(),
    (_PROJECT_ROOT / "ckpt").resolve(),
    _WEB_V2_ROOT,
]


def _to_project_rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(_PROJECT_ROOT.resolve()).as_posix()
    except Exception:
        return path.name


def _resolve_project_path(path_value: str) -> Path:
    p = Path(path_value).expanduser()
    if p.is_absolute():
        return p.resolve()
    return (_PROJECT_ROOT / p).resolve()


def _assert_allowed_path(path: Path, *, detail: str = "Access denied.") -> Path:
    resolved = path.resolve()
    guard_artifact(path)
    if is_online_mode():
        from backend.web_v2.job_access import request_context, request_owners
        request = request_context.get()
        if request is not None:
            try:
                JobRecords().check_artifact(path, request_owners(request), require_grant=True)
            except FileNotFoundError:
                raise HTTPException(404, "File not found") from None
    if not ensure_within_roots(resolved, _ALLOWED_FILE_ROOTS):
        raise HTTPException(status_code=403, detail=detail)
    return resolved


def _resolve_client_file_path(path_str: str, *, allow_ckpt: bool = True) -> Path:
    raw = str(path_str or "").strip()
    if not raw:
        raise HTTPException(status_code=400, detail="File path is required.")
    try:
        resolved = resolve_web_v2_client_path(raw, allowed_areas=("uploads", "results", "work", "sessions", "manifests"))
        return _assert_allowed_path(resolved)
    except ValueError:
        pass
    local_path = _resolve_project_path(raw)
    if local_path.exists():
        if not allow_ckpt and ensure_within_roots(local_path, [(_PROJECT_ROOT / "ckpt").resolve()]):
            raise HTTPException(status_code=403, detail="Access denied.")
        return _assert_allowed_path(local_path)
    raise HTTPException(status_code=404, detail="File not found.")


def _safe_read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        raise HTTPException(status_code=404, detail="File not found.")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=500, detail=f"Invalid JSON file: {to_project_relative_path(path)}") from exc


def _scan_folders_under(root: Path, max_depth: int = 5) -> List[str]:
    if not root or not root.is_dir():
        return []
    _assert_allowed_path(root, detail="Root path is not allowed.")
    if max_depth < 1:
        return []
    result: List[str] = []
    for current, directories, _ in os.walk(root, topdown=True, followlinks=False):
        depth = len(Path(current).relative_to(root).parts)
        descend = []
        for name in directories:
            path = Path(current) / name
            if path.is_symlink():
                continue
            try:
                guard_artifact(path)
            except HTTPException:
                continue
            result.append(_to_project_rel(path))
            if depth + 1 < max_depth:
                descend.append(name)
        # Prune before traversal: hidden and out-of-depth trees are never scanned.
        directories[:] = descend
    return sorted(result)


def _scan_models_in_folder(folder_path: str) -> List[Dict[str, str]]:
    resolved_folder = _resolve_project_path(folder_path) if folder_path else None
    if not resolved_folder or not resolved_folder.is_dir():
        return []
    _assert_allowed_path(resolved_folder)
    folder = resolved_folder
    models: List[Dict[str, str]] = []
    for pt_file in sorted(folder.rglob("*.pt")):
        try: guard_artifact(pt_file)
        except HTTPException: continue
        stem = pt_file.stem
        if any(s in stem for s in ("_lora", "_qlora", "_dora", "_adalora", "_ia3")):
            continue
        models.append(
            {
                "label": str(pt_file.relative_to(folder)),
                "path": _to_project_rel(pt_file),
            }
        )
    return models


def _read_tabular_df(file_path: str, sample_n: int | None = 3) -> pd.DataFrame:
    path = _resolve_client_file_path(file_path)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="File not found.")
    ext = path.suffix.lower()
    try:
        if ext == ".csv":
            return pd.read_csv(path, nrows=sample_n)
        if ext == ".tsv":
            return pd.read_csv(path, sep="\t", nrows=sample_n)
        if ext in {".xlsx", ".xls"}:
            return pd.read_excel(path, nrows=sample_n)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to read file {file_path}: {exc}") from exc
    raise HTTPException(status_code=400, detail=f"Unsupported file type: {ext}. Only csv/tsv/xlsx/xls are supported.")


def _read_tabular_columns(file_path: str) -> List[str]:
    return list(_read_tabular_df(file_path, sample_n=0).columns)


def _load_model_config(model_path: str) -> Dict[str, Any]:
    if not model_path:
        return {}
    model = _resolve_client_file_path(model_path, allow_ckpt=True)
    cfg_path = model.parent / f"{model.stem}.json"
    if not cfg_path.exists():
        return {}
    try:
        return json.loads(cfg_path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _sse(event: str, data: Dict[str, Any]) -> str:
    return encode_event(event, data, ensure_ascii=True)


def _write_test_metrics_csv(output_dir: str, metrics: Dict[str, float]) -> str:
    try:
        # Keep metrics in the job's granted output directory. Replaying a
        # durable log updates this same file instead of creating orphan copies.
        out_dir = (_resolve_project_path(output_dir) if output_dir else
                   get_web_v2_area_dir("results", tool="custom_model", run_id=build_run_id_utc()))
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "test_results_metrics.csv"
        lines = ["Metric,Value"]
        for key, value in sorted(metrics.items()):
            lines.append(f"{key},{value:.6f}")
        csv_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return str(csv_path)
    except Exception:
        return ""


def _training_metrics_download(path: str) -> str:
    from urllib.parse import urlencode
    if not path:
        return ""
    # The storage root may be configured outside the repository. Keep that
    # identity resolvable instead of falling back to a basename.
    value = os.path.relpath(Path(path).resolve(), _PROJECT_ROOT)
    return "/api/custom-model/artifacts/download?" + urlencode({"path": value})


def _check_online_dataset_id(value: str) -> None:
    if is_online_mode() and value:
        if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*(?:/[A-Za-z0-9][A-Za-z0-9_.-]*)?", value)
                or _resolve_project_path(value).exists()):
            raise HTTPException(400, "Use a dataset ID or upload a table.")


def _dataset_inputs() -> DatasetInputs:
    return DatasetInputs(
        read_columns=_read_tabular_columns,
        read_table=_read_tabular_df,
        resolve_file=_resolve_client_file_path,
    )


def _uploaded_training_stats(args: Dict[str, Any]) -> Dict[str, int]:
    return _dataset_inputs().uploaded_training_stats(args)


def _arguments() -> ModelArguments:
    return ModelArguments(
        datasets=_dataset_inputs(),
        require_training_model=_require_training_model,
        check_dataset_id=_check_online_dataset_id,
        resolve_file=_resolve_client_file_path,
        read_json=_safe_read_json,
    )


def _normalize_training_args(payload: Dict[str, Any], constant: Dict[str, Any]) -> Dict[str, Any]:
    return _arguments().training(payload, constant)


def _normalize_evaluation_args(payload: Dict[str, Any], constant: Dict[str, Any]) -> Dict[str, Any]:
    return _arguments().evaluation(payload, constant)


def _normalize_predict_args(payload: Dict[str, Any], constant: Dict[str, Any]) -> Dict[str, Any]:
    return _arguments().predict(payload, constant)


def _queue_owner(request: Request, response: Response):
    return browser_owner(request, response, 'custom')

def _register_task(job, records=None):
    records = records or JobRecords()
    args=job['metadata']['args']
    task=job['metadata']['task']
    title=str(args.get('plm_model') or args.get('model_name') or task)
    title=Path(title).name
    meta=records.register('custom',job['id'],job['owner'],job['kind'],title,job['created'])
    records.protect(get_web_v2_area_dir('results',tool='custom_model'))
    for name in ['artifact_root','output_root']:
        if job['metadata'].get(name):records.grant(job['metadata'][name],'custom',job['owner'])
    # Previous queue jobs already use their own run directory.
    output=args.get('output_dir','')
    if task=='training' and Path(output).name.startswith('run_'):
        records.grant(_resolve_project_path(output),'custom',job['owner'])
    return meta

def _custom_summaries(queue, rows, owner):
    """Bulk-read display metadata. Only legacy jobs without a number need indexing."""
    if not rows:
        return []
    records = JobRecords(queue)
    indexed = {}
    # Stay below SQLite's older bound-variable cap even for long histories.
    for offset in range(0, len(rows), 500):
        ids = [row['id'] for row in rows[offset:offset + 500]]
        indexed.update(records.metadata_for('custom', ids, owner))
    summaries = []
    for row in rows:
        meta = indexed.get(row['id']) or _register_task(row, records)
        summaries.append({**queue.public_row(row), **meta})
    return summaries


def _custom_snapshot(task, owner, limit=100):
    from backend.scheduler import JobQueue
    queue = JobQueue()
    rows = queue.list_rows(owner, 'custom:' + task if task else None, kind_prefix='custom:', limit=limit)
    return _custom_summaries(queue, rows, owner)


def _task_public(identity, owner):
    from backend.scheduler import JobQueue
    queue = JobQueue()
    row = _owned_task(identity, owner, queue=queue)
    return _custom_summaries(queue, [row], owner)[0]


def _copy_response_headers(result,response):
    result.raw_headers.extend((k,v) for k,v in response.raw_headers if k.lower() not in {b'content-length',b'content-type'})
    result.headers['Cache-Control']='private, no-store'
    result.headers['Vary']='Cookie'
    return result

def _create_task(task,script,args,owner):
    from backend.scheduler import launch
    args=dict(args)
    from mcp_tools.tools.capability_policy import CapabilityStore
    capability_tool = 'train_protein_model' if task == 'training' else 'protein_model_predict'
    CapabilityStore().assert_call(capability_tool, args)
    if task == "training": _require_training_model(args)
    run_name='run_'+uuid.uuid4().hex[:16]
    if task=='training':args['output_dir']=str(Path(args.get('output_dir') or 'ckpt/demo')/run_name)
    work=get_web_v2_area_dir('results',tool='custom_model')/run_name
    work.mkdir(parents=True,exist_ok=True)
    if task == 'training' and is_online_mode(): args['output_dir'] = str(work / 'checkpoints')
    command=_build_exec_cmd(script,args)
    env=dict(os.environ,TEMP_OUTPUTS_DIR=str(work))
    timeout=int(os.getenv('VENUS_QUEUE_CUSTOM_TIMEOUT','86400'))
    if task != 'training':
        from mcp_tools.models.factory.runners.checkpoint import prepare
        spec=prepare(command)
        command=spec.argv;env={**spec.env,'TEMP_OUTPUTS_DIR':str(work)};timeout=min(timeout,spec.timeout)
    resource='cpu' if str(args.get('device','')).lower()=='cpu' else 'gpu'
    identity,_=launch(command,owner=owner,kind='custom:'+task,resource=resource,cwd=_PROJECT_ROOT,env=env,
        timeout=timeout,priority=10 if task=='predict' else 0,
        metadata={'capability_tool':capability_tool,'capability_arguments':args,'task':task,'args':args,'artifact_root':str(work.resolve()),'output_root':str(_resolve_project_path(args['output_dir'])) if task=='training' else ''})
    from backend.scheduler import JobQueue
    _register_task(JobQueue().get(identity,owner))
    return identity

_CUSTOM_STREAM_HEARTBEAT = 15.0


async def _task_stream(identity, owner):
    """A silent job must not pin a worker thread or leave a proxy idle."""
    events = _task_events(identity, owner)
    last_send = time.monotonic()
    try:
        async for event in iterate_in_threadpool(events):
            if event is None:
                if time.monotonic() - last_send >= _CUSTOM_STREAM_HEARTBEAT:
                    yield ': keep-alive\n\n'
                    last_send = time.monotonic()
                await asyncio.sleep(.3)
                continue
            yield event
            last_send = time.monotonic()
    finally:
        events.close()


def _task_events(identity, owner):
    from backend.scheduler import JobQueue, TERMINAL
    q = JobQueue()
    job = _owned_task(identity, owner, queue=q)
    identity = job['id']
    task = job['metadata']['task']
    args = job['metadata']['args']
    initial = _custom_summaries(q, [job], owner)[0]
    meta = {key: initial[key] for key in ('job_number', 'title')}
    train_state=TrainingProgress() if task=='training' else None
    csv_path=''
    # The queue transaction is authoritative. Older runs may only have a file.
    spec = json.loads(job.get('dispatch') or (q.files(identity) / 'command.json').read_text())
    yield _sse('start',{'run_id':identity,'command':redact_path_text(' '.join(spec['command'])),'task':task,**meta})
    log=q.files(identity)/'worker.log';log.touch(exist_ok=True)
    # Replaying this durable log rebuilds training curves after browser/server reconnect.
    with log.open(errors='replace') as f:
        last = None
        job = initial
        while True:
            state=(job['status'],job['position'],job['cancel_requested'])
            if state!=last:
                yield _sse('queue',job);last=state
            while True:
                line=f.readline()
                if not line:break
                line=line.rstrip('\n')
                yield _sse('log',{'line':redact_path_text(line)})
                if train_state is not None:
                    for evt in parse_training_line(line,train_state):
                        if evt['event']=='test_results':
                            csv_path=_write_test_metrics_csv(str(args.get('output_dir','')),train_state.test_metrics)
                            evt['data']['csv_download_url']=_training_metrics_download(csv_path)
                        yield _sse(evt['event'],evt['data'])
                        if evt['event']=='training_metrics':
                            epochs=evt['data'].get('epochs',[]);total=int(args.get('num_epochs',0) or 0)
                            if epochs and total:
                                epoch=int(epochs[-1])+1
                                yield _sse('progress',{'progress':min(.98,epoch/total),'message':f'Epoch {epoch}/{total}'})
            if job['status'] in TERMINAL:break
            yield None  # Await the next check outside the thread pool.
            job = {**q.public(identity, owner), **meta}
    done={'success':job['status']=='completed','aborted':job['status']=='cancelled','message':job['message'],
          'run_id':identity,'final_progress':1.0 if job['status']=='completed' else 0.0}
    if train_state is not None:
        done['training_metrics']=train_state.metrics()
        if csv_path:
            done['csv_download_url']=_training_metrics_download(csv_path)
            done['test_metrics']=train_state.test_metrics
    yield _sse('done',done)

def _queued_stream(task,script,args,owner,response):
    try:identity=_create_task(task,script,args,owner)
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc
    return _copy_response_headers(StreamingResponse(_task_stream(identity,owner),media_type='text/event-stream'),response)

def _owned_task(identity, owner, task=None, *, queue=None):
    from backend.scheduler import JobQueue
    try:
        if identity.upper().startswith('VF-'):identity=JobRecords().resolve('custom',identity,owner)
        job = (queue or JobQueue()).get(identity, owner)
        if not job['kind'].startswith('custom:') or (task and job['kind']!='custom:'+task):raise FileNotFoundError(identity)
        return job
    except FileNotFoundError:raise HTTPException(404,'Job not found')

def _abort_task(task,identity,owner):
    from backend.scheduler import JobQueue
    job=_owned_task(identity,owner,task)
    JobQueue().cancel(job['id'],owner)
    return {'aborted':True}

@router.get('/session')
async def custom_session(owner=Depends(_queue_owner)):
    return {'ready':True}

@router.get('/jobs')
async def custom_jobs(task: str='', owner=Depends(_queue_owner)):
    return await run_in_threadpool(_custom_snapshot, task, owner)

@router.get('/job-history')
async def custom_job_history(task: str='', query: str=Query('',max_length=200), status: str='', kind: str='',
                             offset: int=Query(0,ge=0), limit: int=Query(20,ge=1,le=100), owner=Depends(_queue_owner)):
    def load_page():
        # Count and filter all of this owner's tasks, not just the latest 100.
        jobs = _custom_snapshot(task, owner, limit=None)
        return page_jobs(jobs, query=query, status=status, kind=kind, offset=offset, limit=limit)
    return await run_in_threadpool(load_page)


@router.get('/jobs/{identity}')
async def custom_job(identity: str,owner=Depends(_queue_owner)):
    return await run_in_threadpool(_task_public, identity, owner)

@router.post('/jobs/{identity}/stream')
async def custom_job_stream(identity: str, response: Response, owner=Depends(_queue_owner)):
    await run_in_threadpool(_owned_task, identity, owner)
    return _copy_response_headers(StreamingResponse(_task_stream(identity,owner),media_type='text/event-stream'),response)

@router.post('/jobs/{identity}/cancel')
async def custom_job_cancel(identity: str, owner=Depends(_queue_owner)):
    from backend.scheduler import JobQueue
    job=_owned_task(identity,owner)
    JobQueue().cancel(job['id'],owner)
    return _task_public(job['id'],owner)

@router.post('/jobs/{identity}/retry')
async def custom_job_retry(identity: str, owner=Depends(_queue_owner)):
    old=_owned_task(identity,owner);task=old['metadata']['task']
    if old['status'] not in {'failed','interrupted','cancelled'}:raise HTTPException(409,'Only stopped tasks can retry')
    if task!='training':_require_local_custom_model('custom_model_'+task)
    script={'training':'src/train.py','evaluation':'src/evaluate.py','predict':'src/predict.py'}[task]
    identity=_create_task(task,script,old['metadata']['args'],owner)
    return _task_public(identity,owner)


class GenericArgsRequest(BaseModel):
    args: Dict[str, Any] = Field(default_factory=dict)


class DatasetPreviewRequest(BaseModel):
    dataset_selection: str = "Custom"
    dataset_config: str = ""
    dataset_custom: str = ""
    train_file: str = ""
    valid_file: str = ""
    test_file: str = ""
    training: bool = False
    sequence_column_name: str = "aa_seq"
    label_column_name: str = "label"
    problem_type: str = "single_label_classification"


class PredictBatchTextRequest(BaseModel):
    text: str = ""
    filename: str = "batch_input.fasta"


@router.get("/meta")
async def get_meta():
    data = _safe_read_json(_CONSTANT_PATH)
    return {
        "plm_models": data.get("plm_models", {}),
        "training_plm_models": {name: model for name, model in data.get("plm_models", {}).items()
                                if not is_online_mode() or model == ONLINE_TRAINING_MODEL},
        "online_training": is_online_mode(),
        "dataset_configs": data.get("dataset_configs", {}),
        "training_methods": [
            "full",
            "freeze",
            "ses-adapter",
            "plm-lora",
            "plm-qlora",
            "plm-adalora",
            "plm-dora",
            "plm-ia3",
        ],
        "pooling_methods": ["mean", "attention1d", "light_attention"],
        "problem_types": [
            "single_label_classification",
            "multi_label_classification",
            "regression",
            "residue_single_label_classification",
            "residue_multi_label_classification",
            "residue_regression",
        ],
        "metrics_options": [
            "accuracy",
            "mcc",
            "f1",
            "precision",
            "recall",
            "auroc",
            "aupr",
            "f1_max",
            "f1_positive",
            "f1_negative",
            "spearman_corr",
            "mse",
        ],
        "structure_seq_options": ["foldseek_seq", "ss8_seq"],
    }


@router.get("/models/folders")
async def model_folders(root: str = Query(default="ckpt"), max_depth: int = Query(default=5, ge=1, le=10), owner=Depends(_queue_owner)):
    if is_online_mode():
        from backend.scheduler import JobQueue
        return {"folders": [_to_project_rel(Path(j['metadata']['output_root']))
                            for item in JobQueue().list(owner, 'custom:training')
                            for j in [JobQueue().get(item['id'], owner)]
                            if j['metadata'].get('output_root') and Path(j['metadata']['output_root']).is_dir()]}
    root_path = _resolve_project_path(root)
    _assert_allowed_path(root_path, detail="Root path is not allowed.")
    base = [_to_project_rel(root_path)] if root_path.is_dir() else []
    return {"folders": base + _scan_folders_under(root_path, max_depth=max_depth)}


@router.get("/models")
async def models_in_folder(folder: str):
    return {"models": _scan_models_in_folder(folder)}


@router.get("/models/config")
async def model_config(model_path: str):
    return {"config": _load_model_config(model_path)}


@router.post("/upload")
async def upload_custom_model_file(file: UploadFile = File(...), owner=Depends(_queue_owner)):
    filename = os.path.basename(file.filename or f"custom-model-{uuid.uuid4().hex}.csv")
    ext = Path(filename).suffix.lower()
    if ext not in {".csv", ".tsv", ".xlsx", ".xls"}:
        raise HTTPException(status_code=400, detail="Only .csv/.tsv/.xlsx/.xls files are supported.")
    run_id = build_run_id_utc()
    upload_dir = get_web_v2_area_dir("uploads", tool="custom_model", run_id=run_id)
    JobRecords().grant(upload_dir, 'custom', owner)
    save_path = upload_dir / make_web_v2_upload_name(1, filename)
    from backend.web_v2.upload_limits import save_upload
    size = await save_upload(file, save_path)
    headers = _read_tabular_columns(str(save_path))
    create_run_manifest(
        run_id=run_id,
        tool="custom_model",
        status="uploaded",
        inputs=[{"path": str(save_path), "name": filename, "size": size}],
    )
    return {"file_path": to_web_v2_public_path(save_path), "name": filename, "suffix": ext, "columns": headers, "run_id": run_id}


@router.post("/predict/upload")
async def upload_predict_input_file(file: UploadFile = File(...), owner=Depends(_queue_owner)):
    filename = os.path.basename(file.filename or f"predict-input-{uuid.uuid4().hex}.fasta")
    ext = Path(filename).suffix.lower()
    if ext not in {".csv", ".tsv", ".xlsx", ".xls", ".fasta", ".fa", ".txt"}:
        raise HTTPException(status_code=400, detail="Only .csv/.tsv/.xlsx/.xls/.fasta/.fa/.txt files are supported.")
    run_id = build_run_id_utc()
    upload_dir = get_web_v2_area_dir("uploads", tool="custom_model", run_id=run_id)
    JobRecords().grant(upload_dir, 'custom', owner)
    save_path = upload_dir / make_web_v2_upload_name(1, filename)
    from backend.web_v2.upload_limits import save_upload
    size = await save_upload(file, save_path)
    headers: List[str] = []
    if ext in {".csv", ".tsv", ".xlsx", ".xls"}:
        headers = _read_tabular_columns(str(save_path))
    create_run_manifest(
        run_id=run_id,
        tool="custom_model",
        status="uploaded",
        inputs=[{"path": str(save_path), "name": filename, "size": size}],
    )
    return {"file_path": to_web_v2_public_path(save_path), "name": filename, "suffix": ext, "columns": headers, "run_id": run_id}


@router.post("/predict/text-upload")
async def upload_predict_text(payload: PredictBatchTextRequest, owner=Depends(_queue_owner)):
    text = str(payload.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="FASTA text cannot be empty.")
    filename = os.path.basename(str(payload.filename or "batch_input.fasta").strip()) or "batch_input.fasta"
    suffix = Path(filename).suffix.lower()
    if suffix not in {".fasta", ".fa", ".txt"}:
        filename = f"{Path(filename).stem}.fasta"
    run_id = build_run_id_utc()
    upload_dir = get_web_v2_area_dir("uploads", tool="custom_model", run_id=run_id)
    JobRecords().grant(upload_dir, 'custom', owner)
    save_path = upload_dir / make_web_v2_upload_name(1, filename)
    from backend.web_v2.upload_limits import check_upload_size
    check_upload_size(len(text.encode("utf-8")))
    save_path.write_text(text, encoding="utf-8")
    create_run_manifest(
        run_id=run_id,
        tool="custom_model",
        status="uploaded",
        inputs=[{"path": str(save_path), "name": filename, "size": len(text.encode('utf-8'))}],
    )
    return {"file_path": to_web_v2_public_path(save_path), "name": filename, "suffix": Path(filename).suffix.lower(), "columns": [], "run_id": run_id}


@router.get("/dataset/config-values")
async def dataset_config_values(dataset_config: str):
    constant = _safe_read_json(_CONSTANT_PATH)
    dataset_configs = constant.get("dataset_configs", {})
    if dataset_config not in dataset_configs:
        raise HTTPException(status_code=400, detail=f"Unknown dataset config: {dataset_config}")
    cfg = _safe_read_json(Path(dataset_configs[dataset_config]))
    metrics = cfg.get("metrics", [])
    if isinstance(metrics, str):
        metrics = [x.strip() for x in metrics.split(",") if x.strip()]
    if not isinstance(metrics, list):
        metrics = []
    structure_seq = cfg.get("structure_seq", [])
    if isinstance(structure_seq, str):
        structure_seq = [x.strip() for x in structure_seq.split(",") if x.strip()]
    if not isinstance(structure_seq, list):
        structure_seq = []
    return {
        "problem_type": cfg.get("problem_type"),
        "num_labels": cfg.get("num_labels"),
        "metrics": [x for x in metrics if isinstance(x, str)],
        "sequence_column_name": cfg.get("sequence_column_name"),
        "label_column_name": cfg.get("label_column_name"),
        "structure_seq": [x for x in structure_seq if isinstance(x, str)],
        "pdb_dir": cfg.get("pdb_dir"),
    }


@router.post("/dataset/preview")
async def dataset_preview(payload: DatasetPreviewRequest):
    constant = _safe_read_json(_CONSTANT_PATH)
    dataset_configs = constant.get("dataset_configs", {})

    try:
        if payload.dataset_selection == "Pre-defined":
            if payload.dataset_config not in dataset_configs:
                raise HTTPException(status_code=400, detail=f"Unknown dataset config: {payload.dataset_config}")
            cfg = _safe_read_json(Path(dataset_configs[payload.dataset_config]))
            dataset_name = cfg.get("dataset", "")
        elif any(str(path or "").strip() for path in (payload.train_file, payload.valid_file, payload.test_file)):
            return await run_in_threadpool(_dataset_inputs().preview_upload, payload.model_dump())
        else:
            if not payload.dataset_custom:
                raise HTTPException(status_code=400, detail="Custom dataset path is required")
            _check_online_dataset_id(payload.dataset_custom)
            dataset_name = payload.dataset_custom

        return await run_in_threadpool(preview_dataset, dataset_name)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to preview dataset: {exc}") from exc


def _prepare_arguments(
    normalize: Callable[[Dict[str, Any], Dict[str, Any]], Dict[str, Any]],
    fields: Dict[str, Any],
) -> Dict[str, Any]:
    """Read configuration and validate tables together in the request's worker thread."""
    return normalize(fields, _safe_read_json(_CONSTANT_PATH))


@router.post("/training/preview")
async def training_preview(payload: GenericArgsRequest):
    args = await run_in_threadpool(_prepare_arguments, _normalize_training_args, payload.args)
    return {"command": redact_path_text(preview_command(args)), "args": args}


@router.post("/evaluation/preview")
async def evaluation_preview(payload: GenericArgsRequest):
    _require_local_custom_model("custom_model_evaluation")
    args = await run_in_threadpool(_prepare_arguments, _normalize_evaluation_args, payload.args)
    return {"command": redact_path_text(preview_eval_command(args)), "args": args}


@router.post("/predict/preview")
async def predict_preview(payload: GenericArgsRequest):
    _require_local_custom_model("custom_model_predict")
    args = await run_in_threadpool(_prepare_arguments, _normalize_predict_args, payload.args)
    return {
        "command": redact_path_text(preview_predict_command(args, payload.args.get("prediction_mode") == "batch")),
        "args": args,
    }


@router.post("/training/start")
async def training_start(payload: GenericArgsRequest, response: Response, owner=Depends(_queue_owner)):
    args = await run_in_threadpool(_prepare_arguments, _normalize_training_args, payload.args)
    return _queued_stream("training", "src/train.py", args, owner, response)


@router.post("/evaluation/start")
async def evaluation_start(payload: GenericArgsRequest, response: Response, owner=Depends(_queue_owner)):
    _require_local_custom_model("custom_model_evaluation")
    args = await run_in_threadpool(_prepare_arguments, _normalize_evaluation_args, payload.args)
    return _queued_stream("evaluation", "src/evaluate.py", args, owner, response)


@router.post("/predict/start")
async def predict_start(payload: GenericArgsRequest, response: Response, owner=Depends(_queue_owner)):
    _require_local_custom_model("custom_model_predict")
    args = await run_in_threadpool(_prepare_arguments, _normalize_predict_args, payload.args)
    return _queued_stream("predict", "src/predict.py", args, owner, response)


@router.post("/training/abort")
async def training_abort(job_id: str, owner=Depends(_queue_owner)):
    return _abort_task("training",job_id,owner)


@router.post("/evaluation/abort")
async def evaluation_abort(job_id: str, owner=Depends(_queue_owner)):
    return _abort_task("evaluation",job_id,owner)


@router.post("/predict/abort")
async def predict_abort(job_id: str, owner=Depends(_queue_owner)):
    return _abort_task("predict",job_id,owner)


@router.get("/artifacts/download")
async def download_artifact(path: str):
    target = _resolve_client_file_path(path, allow_ckpt=True)
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="Artifact not found")
    if not ensure_within_roots(target, _ALLOWED_FILE_ROOTS):
        raise HTTPException(status_code=403, detail="Access denied")
    return FileResponse(path=str(target), filename=target.name, media_type="application/octet-stream", headers={'Cache-Control':'private, no-store','Vary':'Cookie'})
