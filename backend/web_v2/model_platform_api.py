"""HTTP boundary for browser-private models, uploads, jobs and standalone tools."""
import json
from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile, Query
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool
from backend.web_v2.model_platform import Platform, attachment_outputs
from backend.web_v2 import profile_registry
from backend.web_v2.search_readiness import SearchSourceUnavailable

router = APIRouter(prefix='/api/model-platform', tags=['Model platform'])
service = Platform()
COOKIE = 'vf_model_workspace'


def owner(request: Request, response: Response):
    from backend.web_v2.job_access import browser_owner
    return browser_owner(request, response, 'platform', service.session)


async def call(fn, *args, **kwargs):
    try:
        return await run_in_threadpool(fn, *args, **kwargs)
    except profile_registry.IndexUnavailable:
        raise HTTPException(503, 'Pfam profile index temporarily unavailable') from None
    except SearchSourceUnavailable:
        raise HTTPException(503, 'Search source temporarily unavailable. No job was submitted.',
                            headers={'X-Venus-Error': 'search-source-unavailable'}) from None
    except FileNotFoundError:
        raise HTTPException(404, 'Item not found')
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(422, str(exc)[:300])


@router.get('/session')
def session(who=Depends(owner)):
    return {'ready': True}


@router.get('/allowance')
def compute_allowance(who=Depends(owner)):
    from backend.compute.admission import allowance
    return allowance(who)


@router.get('/catalog')
async def plaza_catalog(query: str = Query('', max_length=200), category: str = '', source: str = '', mine: bool = False,
                        kind: str = Query('', pattern='^(|model|tool|profile)$'), offset: int = Query(0, ge=0),
                        limit: int = Query(24, ge=1, le=100), model_type: str = Query('', pattern='^(|foundation|pretrained|finetuned|trained|tool|profile)$'), who=Depends(owner)):
    return await call(service.plaza_catalog, who, query, category, source, mine, kind, offset, limit, model_type)


@router.get('/profiles/{identity}')
async def profile(identity: str):
    """Public metadata for a fixed-reference browser model. No prediction job is created."""
    return await call(profile_registry.detail, identity)


@router.get('/models')
async def catalog(query: str = Query('', max_length=200), category: str = '', source: str = '', mine: bool = False,
                  mode: str = Query('advanced', pattern='^(quick|advanced)$'), offset: int = Query(0, ge=0), limit: int = Query(24, ge=1, le=100), who=Depends(owner)):
    return await call(service.catalog, who, query, category, source, mine, offset, limit, mode)


@router.get('/models/{identity}')
async def model(identity: str, who=Depends(owner)):
    return await call(service.model, who, identity, True)


@router.patch('/models/{identity}/visibility')
async def visibility(identity: str, body: dict, who=Depends(owner)):
    if not identity.startswith('user:'):
        raise HTTPException(422, 'Only your own models can be published')
    return await call(service.visibility, who, identity[5:], body.get('visibility'))


@router.get('/datasets')
async def datasets(who=Depends(owner)):
    return await call(service.datasets, who)


@router.post('/datasets')
async def upload(file: UploadFile = File(...), who=Depends(owner)):
    from backend.web_v2.upload_limits import read_upload
    content = await read_upload(file)
    return await call(service.upload, who, file.filename or 'data.csv', content)


@router.post('/train')
async def train(body: dict, who=Depends(owner)):
    return await call(service.start, who, 'train', body)


@router.post('/predict')
async def predict(body: dict, who=Depends(owner)):
    return await call(service.start, who, 'predict', body)


@router.get('/tools/{identity}')
async def tool(identity: str, who=Depends(owner)):
    return await call(service.tool, identity)


@router.post('/tools/run')
async def run_tool(body: dict, who=Depends(owner)):
    return await call(service.start, who, 'tool', body)


@router.get('/job-history')
async def job_history(query: str = Query('', max_length=200), status: str = '', kind: str = '',
                      offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100), who=Depends(owner)):
    return await call(service.job_page, who, query=query, status=status, kind=kind, offset=offset, limit=limit)


@router.get('/jobs/{identity}')
async def job(identity: str, who=Depends(owner)):
    return await call(service.job, who, identity)


def _completed_result(who, identity):
    # Resolve ownership before returning status or expiry information.
    identity = service.resolve_job(who, identity)
    job = service.owned('jobs', identity, who)
    if job['status'] != 'completed':
        raise HTTPException(409, 'Results are not ready')
    path = service.root / 'results' / (identity + '.json')
    if not path.is_file():
        raise HTTPException(410, 'The result file is no longer available', headers={'Cache-Control': 'no-store'})
    return identity, job, path


def _attachment_response(path, work):
    """Keep internal archive paths on disk only. Match the names used in the ZIP."""
    work = work.resolve()
    try:
        data = json.loads(path.read_bytes())
        for output in attachment_outputs(data):
            output['artifacts'] = [
                (work / name).resolve().relative_to(work).as_posix() for name in output['artifacts']
            ]
        content = json.dumps(data, ensure_ascii=False, allow_nan=False).encode()
    except (OSError, ValueError, TypeError, RuntimeError):
        # Never echo an invalid host path from a historical result.
        raise HTTPException(410, 'Result files are unavailable', headers={'Cache-Control': 'no-store'}) from None
    return Response(content, media_type='application/json', headers={
        'Content-Disposition': 'attachment; filename="results.json"',
        'Cache-Control': 'no-store',
    })


@router.get('/jobs/{identity}/result')
async def result(identity: str, who=Depends(owner)):
    identity, job, path = await call(_completed_result, who, identity)
    if not isinstance(job.get('result'), dict) or job['result'].get('artifacts_download'):
        return await run_in_threadpool(_attachment_response, path, service.root / 'work' / identity)
    return FileResponse(path, media_type='application/json', filename='results.json', headers={'Cache-Control': 'no-store'})


@router.get('/jobs')
async def jobs(who=Depends(owner)):
    return await call(service.jobs, who)

@router.get('/jobs/{identity}/artifacts')
async def artifacts(identity: str, who=Depends(owner)):
    identity, _, _ = await call(_completed_result, who, identity)
    try:
        archive = await run_in_threadpool(service.artifact_archive, who, identity)
    except (OSError, ValueError, RuntimeError):
        raise HTTPException(410, 'Result files are unavailable', headers={'Cache-Control': 'no-store'}) from None
    return FileResponse(archive,media_type='application/zip',filename='model-results.zip',headers={'Cache-Control':'no-store'})

@router.post('/jobs/{identity}/cancel')
async def cancel_job(identity: str, who=Depends(owner)):
    return await call(service.cancel_job, who, identity)

@router.post('/jobs/{identity}/retry')
async def retry_job(identity: str, who=Depends(owner)):
    return await call(service.retry_job, who, identity)
