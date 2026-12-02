"""Exercise the actual upload handlers without starting AI/queue services."""
import ast
import asyncio
import io
import os
from pathlib import Path
from types import SimpleNamespace
from typing import List
from unittest.mock import AsyncMock
import uuid

import pytest
from fastapi import Depends, File, HTTPException, Query, Request, UploadFile
from starlette.datastructures import UploadFile as Uploaded

from backend.web_v2 import upload_limits

ROOT=Path(__file__).resolve().parents[2]
HANDLERS=[
    ('chat_api/attachments.py','upload_attachments','agent'),
    ('report_api.py','upload','report'),
    ('model_platform_api.py','upload','platform'),
    ('custom_model_api.py','upload_custom_model_file','custom'),
    ('custom_model_api.py','upload_predict_input_file','predict'),
    ('advanced_tools_api.py','upload_advanced_file','advanced'),
    ('quick_tools_api.py','upload_quick_tool_file','quick'),
    ('workspace_api.py','upload_workspace_file','workspace'),
    ('workspace_api.py','replace_workspace_file','replace'),
]


@pytest.mark.parametrize('path,name,kind',HANDLERS)
def test_enabled_upload_routes_reject_online_oversize(tmp_path,monkeypatch,path,name,kind):
    monkeypatch.setenv('WEBUI_V2_MODE','online')
    folder=tmp_path/'uploads';folder.mkdir(); existing=folder/'existing.csv';existing.write_bytes(b'original')
    state={'agent_session_dir':str(folder),'temp_files':[]}
    async def get(*args):return state
    async def call(fn,*args):return fn(*args)
    async def no_op(*args):return None
    def owner(*args):return 'owner'
    service=SimpleNamespace(session_folder=lambda sid:folder,upload=lambda *args:None)
    def new_path(*args):
        if kind=='quick':return 'run',folder/'input.pdb','input.pdb'
        return 'run',folder/'input.pdb'
    scope=dict(os=os,Path=Path,uuid=uuid,List=List,UploadFile=UploadFile,File=File,Request=Request,Depends=Depends,Query=Query,
        HTTPException=HTTPException,_get_session_or_404=get,_assert_session_access=lambda *a:None,_record_access_event=lambda *a:None,
        make_web_v2_upload_name=lambda i,name:name,to_web_v2_public_path=str,access=get,service=service,call=call,
        _queue_owner=owner,owner=owner,build_run_id_utc=lambda:'run',get_web_v2_area_dir=lambda *a,**k:folder,
        JobRecords=lambda:SimpleNamespace(grant=lambda *a:None),_new_upload_path=new_path,
        _owner_key_for_request=owner,_ALLOWED_UPLOAD_SUFFIX={'.csv','.pdb'},
        resolve_web_v2_client_path=lambda *a,**k:existing,_assert_user_upload_bucket=lambda *a:None,
        _load_workspace_index=lambda:{},_assert_online_workspace_access=no_op,_bucket_from_relative=lambda path:'user_upload')
    tree=ast.parse((ROOT/'backend/web_v2'/path).read_text(encoding='utf-8'))
    node=next(n for n in tree.body if isinstance(n,ast.AsyncFunctionDef) and n.name==name);node.decorator_list=[]
    exec(compile(ast.Module([node],type_ignores=[]),path,'exec'),scope)
    file=Uploaded(io.BytesIO(b'no read needed'),filename='input.pdb' if kind in {'quick','advanced'} else 'input.csv',size=upload_limits.ONLINE_FILE_BYTES+1)
    if kind=='agent':args={'session_id':'owned','request':None,'files':[file]}
    elif kind in {'custom','predict'}:args={'file':file,'owner':'owner'}
    elif kind in {'platform','report'}:args={'file':file,'who':'owner'}
    elif kind=='replace':args={'file':file,'request':None,'storage_path':'existing.csv'}
    elif kind=='workspace':args={'file':file,'request':None}
    else:args={'file':file}
    with pytest.raises(HTTPException) as error:asyncio.run(scope[name](**args))
    assert error.value.status_code==413
    assert '10 MB' in error.value.detail
    assert existing.read_bytes()==b'original'
    assert list(folder.iterdir()) == [existing]


@pytest.fixture
def scientist_upload(monkeypatch, tmp_path):
    import config
    from backend.web_v2.chat_api import science_goals

    # Each test represents a fresh deployment with its own mode snapshot.
    monkeypatch.setattr(config, "_config", None)
    monkeypatch.setattr(science_goals, "access", AsyncMock())
    monkeypatch.setattr(science_goals.service, "session_folder", lambda session_id: tmp_path)
    return science_goals.upload_research_inputs


@pytest.mark.parametrize("size", [12, upload_limits.ONLINE_FILE_BYTES + 1])
def test_online_scientist_rejects_upload_before_reading(scientist_upload, monkeypatch, tmp_path, size):
    from backend.web_v2.online_access import SCIENTIST_LOCAL_ONLY

    monkeypatch.setenv("WEBUI_V2_MODE", "online")
    file = Uploaded(io.BytesIO(), filename="input.csv", size=size)
    file.read = AsyncMock(side_effect=AssertionError("Disabled Scientist must reject before reading"))
    with pytest.raises(HTTPException) as error:
        asyncio.run(scientist_upload("owned", None, [file]))

    assert error.value.status_code == 403
    assert error.value.detail == SCIENTIST_LOCAL_ONLY
    file.read.assert_not_awaited()
    assert not list(tmp_path.iterdir())


def test_local_scientist_saves_file_above_online_limit(scientist_upload, monkeypatch, tmp_path):
    monkeypatch.setenv("WEBUI_V2_MODE", "local")
    data = b"n\n" + b"1\n" * (upload_limits.ONLINE_FILE_BYTES // 2)
    file = Uploaded(io.BytesIO(data), filename="input.csv", size=len(data))
    response = asyncio.run(scientist_upload("owned", None, [file]))

    record, = response["files"]
    assert record["size"] == len(data)
    assert (tmp_path / "uploads" / record["id"] / "input.csv").read_bytes() == data


@pytest.mark.parametrize("mode", ["local", "online"])
def test_scientist_http_upload_enforces_mode_before_multipart(scientist_upload, monkeypatch, tmp_path, mode):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from starlette.formparsers import MultiPartParser

    from backend.web_v2.chat_api import science_goals
    from backend.web_v2.online_access import SCIENTIST_LOCAL_ONLY

    monkeypatch.setenv("WEBUI_V2_MODE", mode)
    parse = AsyncMock()
    original_parse = MultiPartParser.parse

    async def record_parse(parser):
        await parse()
        return await original_parse(parser)

    monkeypatch.setattr(MultiPartParser, "parse", record_parse)
    app = FastAPI()
    app.include_router(science_goals.router)
    with TestClient(app) as client:
        response = client.post(
            "/sessions/owned/science-goals/uploads",
            files={"files": ("counts.csv", b"n\n1\n", "text/csv")},
        )

    if mode == "online":
        assert response.status_code == 403
        assert response.json()["detail"] == SCIENTIST_LOCAL_ONLY
        parse.assert_not_awaited()
        assert not list(tmp_path.iterdir())
    else:
        assert response.status_code == 200
        parse.assert_awaited_once()
        record, = response.json()["files"]
        assert (tmp_path / "uploads" / record["id"] / "counts.csv").read_bytes() == b"n\n1\n"
    science_goals.access.assert_awaited_once()


def test_online_scientist_body_routes_keep_access_and_method_checks(scientist_upload, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from backend.web_v2.chat_api import science_goals
    from backend.web_v2.online_access import SCIENTIST_LOCAL_ONLY

    monkeypatch.setenv("WEBUI_V2_MODE", "online")
    app = FastAPI()
    app.include_router(science_goals.router)
    base = "/sessions/owned/science-goals"
    with TestClient(app) as client:
        for path in [base, base + "/example/input"]:
            response = client.post(path, json={})
            assert response.status_code == 403
            assert response.json()["detail"] == SCIENTIST_LOCAL_ONLY

        science_goals.access.side_effect = HTTPException(404, "Unknown session")
        assert client.post(base + "/uploads").status_code == 404
        assert client.get(base + "/uploads").status_code == 405
