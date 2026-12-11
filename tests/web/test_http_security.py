import pytest
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.testclient import TestClient

from backend.web_v2.http_security import require_same_origin, secure_request
from backend.web_v2.job_access import browser_owner
from backend.web_v2.online_access import VisitorMiddleware


@pytest.fixture(autouse=True)
def clean_public_origin(monkeypatch):
    monkeypatch.delenv('WEBUI_V2_PUBLIC_ORIGIN', raising=False)


def request(origin=None, *, host='venus.example', proto=None, peer='127.0.0.1', site=None, scheme='http'):
    headers=[(b'host',host.encode())]
    for key,value in [('origin',origin),('x-forwarded-proto',proto),('sec-fetch-site',site)]:
        if value is not None:headers.append((key.encode(),value.encode()))
    return Request({'type':'http','method':'POST','scheme':scheme,'path':'/api/jobs','headers':headers,'client':(peer,1234),'server':('venus.example',80),'query_string':b''})


@pytest.mark.parametrize('origin', ['https://evil.example','http://venus.example:8080','http://venus.example:0','null','https://venus.example','http://venus.example/path','http://user@venus.example','http://venus.example:bad','http://[invalid'])
def test_origin_rejects_cross_site_scheme_port_and_malformed_input(origin, monkeypatch):
    monkeypatch.delenv('VENUS_TRUSTED_PROXIES',raising=False)
    with pytest.raises(HTTPException) as error:require_same_origin(request(origin))
    assert error.value.status_code==403


def test_normalized_origin_and_command_line_clients_remain_supported(monkeypatch):
    monkeypatch.delenv('VENUS_TRUSTED_PROXIES',raising=False)
    require_same_origin(request('http://VENUS.EXAMPLE:80'))
    require_same_origin(request())
    with pytest.raises(HTTPException):require_same_origin(request(site='cross-site'))


def test_only_explicitly_trusted_proxies_can_select_https(monkeypatch):
    monkeypatch.setenv('VENUS_TRUSTED_PROXIES','127.0.0.1/32')
    trusted=request('https://venus.example',proto='https')
    assert secure_request(trusted);require_same_origin(trusted)
    forged=request('https://venus.example',proto='https',peer='198.51.100.42')
    assert not secure_request(forged)
    with pytest.raises(HTTPException):require_same_origin(forged)


@pytest.mark.parametrize('source',['platform','custom','report','mcp'])
def test_private_job_cookies_are_secure_behind_tls_proxy(source,monkeypatch):
    monkeypatch.setenv('VENUS_TRUSTED_PROXIES','127.0.0.1/32')
    response=Response();browser_owner(request('https://venus.example',proto='https'),response,source)
    cookie=next(h for h in response.headers.getlist('set-cookie')if 'Max-Age=31536000' in h)
    assert all(flag in cookie for flag in ['Secure','HttpOnly','SameSite=strict','Path=/api'])


def test_api_middleware_protects_legacy_mutations_before_the_handler(monkeypatch):
    monkeypatch.delenv('VENUS_TRUSTED_PROXIES',raising=False)
    called=[];app=FastAPI();app.add_middleware(VisitorMiddleware)
    @app.post('/api/legacy/run')
    def mutation():called.append(True);return {'ok':True}
    with TestClient(app)as client:
        assert client.post('/api/legacy/run',headers={'Origin':'https://evil.example'}).status_code==403
        assert not called
        assert client.post('/api/legacy/run',headers={'Origin':'http://testserver'}).status_code==200
        assert len(called)==1


def test_public_https_origin_handles_tls_termination_without_forwarded_headers(monkeypatch):
    monkeypatch.delenv('VENUS_TRUSTED_PROXIES', raising=False)
    monkeypatch.setenv('WEBUI_V2_PUBLIC_ORIGIN', 'https://venus.example')
    proxied = request('https://venus.example')
    assert secure_request(proxied)
    require_same_origin(proxied)
    response = Response()
    browser_owner(proxied, response, 'platform')
    assert 'Secure' in response.headers.getlist('set-cookie')[0]
    with pytest.raises(HTTPException):
        require_same_origin(request('http://venus.example'))
    with pytest.raises(HTTPException):
        require_same_origin(request('https://untrusted.invalid'))
    with pytest.raises(HTTPException):
        require_same_origin(request('https://venus.example', site='cross-site'))


@pytest.mark.parametrize('host', ['127.0.0.1:18630', 'venus.example:8443', 'other.example', 'venus.example.evil.invalid'])
def test_public_origin_does_not_change_other_hosts_or_ports(host, monkeypatch):
    monkeypatch.delenv('VENUS_TRUSTED_PROXIES', raising=False)
    monkeypatch.setenv('WEBUI_V2_PUBLIC_ORIGIN', 'https://venus.example')
    local = request('http://' + host, host=host)
    assert not secure_request(local)
    require_same_origin(local)
    with pytest.raises(HTTPException):
        require_same_origin(request('https://venus.example', host=host))


@pytest.mark.parametrize('origin', ['https://venus.example/path', 'https://user@venus.example', 'https://venus.example:bad', 'https://*.example', 'null'])
def test_invalid_public_configuration_cannot_trust_an_origin(origin, monkeypatch):
    monkeypatch.delenv('VENUS_TRUSTED_PROXIES', raising=False)
    monkeypatch.setenv('WEBUI_V2_PUBLIC_ORIGIN', origin)
    assert not secure_request(request('https://venus.example'))
    with pytest.raises(HTTPException):
        require_same_origin(request('https://venus.example'))


def test_multipart_upload_through_public_origin_and_local_tunnel(monkeypatch):
    monkeypatch.delenv('VENUS_TRUSTED_PROXIES', raising=False)
    monkeypatch.setenv('WEBUI_V2_PUBLIC_ORIGIN', 'https://venus.example')
    app = FastAPI(); app.add_middleware(VisitorMiddleware)
    received = []
    @app.post('/api/advanced-tools/upload')
    async def upload(request: Request):
        body = await request.body()
        received.append(body)
        return {'bytes': len(body)}
    with TestClient(app, base_url='http://venus.example') as client:
        # Browser sees HTTPS, while the API connection is plain HTTP.
        response = client.post('/api/advanced-tools/upload', headers={'Origin': 'https://venus.example'}, files={'file': ('test.pdb', b'HEADER    UPLOAD TEST\nEND\n')})
        assert response.status_code == 200
        assert b'test.pdb' in received[-1]
        denied = client.post('/api/advanced-tools/upload', headers={'Origin': 'https://untrusted.invalid'}, files={'file': ('test.pdb', b'END\n')})
        assert denied.status_code == 403 and len(received) == 1
    with TestClient(app, base_url='http://127.0.0.1:18630') as client:
        assert client.post('/api/advanced-tools/upload', headers={'Origin': 'http://127.0.0.1:18630'}, files={'file': ('test.pdb', b'END\n')}).status_code == 200


@pytest.mark.parametrize('public', ['https://venus.example', 'https://venus.example:8443'])
def test_workspace_behind_a_host_rewriting_ingress(public, monkeypatch):
    monkeypatch.setenv('WEBUI_V2_PUBLIC_ORIGIN', public)
    monkeypatch.setenv('VENUS_TRUSTED_PROXIES', '127.0.0.1/32')
    forwarded = public.removeprefix('https://')
    app = FastAPI()
    app.add_middleware(VisitorMiddleware)

    @app.post('/api/model-platform/predict')
    def submit(request: Request, response: Response):
        browser_owner(request, response, 'platform')
        return {'accepted': True}

    headers = {'Origin': public, 'Sec-Fetch-Site': 'same-origin',
               'X-Forwarded-Proto': 'https', 'X-Forwarded-Host': forwarded}
    with TestClient(app, base_url='http://upstream:7863', client=('127.0.0.1', 1234)) as client:
        accepted = client.post('/api/model-platform/predict', headers=headers)
        assert accepted.status_code == 200
        assert any('Secure' in cookie and 'HttpOnly' in cookie
                   for cookie in accepted.headers.get_list('set-cookie'))
        for changed in [{'Origin': 'https://upstream:7863'}, {'Origin': 'null'},
                        {'Sec-Fetch-Site': 'cross-site'}, {'X-Forwarded-Host': 'different.example'},
                        {'X-Forwarded-Host': forwarded + ', other.example'}, {'X-Forwarded-Proto': 'http'}]:
            denied = client.post('/api/model-platform/predict', headers={**headers, **changed})
            assert denied.status_code == 403
            assert denied.headers['X-Venus-Error'] == 'workspace-origin'


@pytest.mark.parametrize(('peer', 'configured'), [('198.51.100.7', True), ('127.0.0.1', False)])
def test_forwarded_origin_needs_both_trusted_peer_and_explicit_public_origin(monkeypatch, peer, configured):
    monkeypatch.setenv('VENUS_TRUSTED_PROXIES', '127.0.0.1/32')
    if configured:
        monkeypatch.setenv('WEBUI_V2_PUBLIC_ORIGIN', 'https://venus.example')
    req = request('https://venus.example', host='upstream:7863', proto='https', peer=peer)
    req.scope['headers'].append((b'x-forwarded-host', b'venus.example'))
    with pytest.raises(HTTPException) as error:
        require_same_origin(req)
    assert error.value.status_code == 403
