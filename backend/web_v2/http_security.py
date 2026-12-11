"""Shared browser/proxy security boundary for API identities and mutations."""
from datetime import datetime, timezone
import ipaddress
import logging
import os
from urllib.parse import urlsplit

from fastapi import HTTPException


def normalized_origin(value):
    parsed = urlsplit(value)
    if (parsed.scheme not in {'http', 'https'} or not parsed.hostname
            or parsed.username is not None or parsed.password is not None
            or parsed.path not in {'', '/'} or parsed.query or parsed.fragment):
        raise ValueError('Invalid origin')
    port = parsed.port if parsed.port is not None else (443 if parsed.scheme == 'https' else 80)
    return parsed.scheme, parsed.hostname, port


def _trusted_proxy(address):
    try:
        peer = ipaddress.ip_address(address)
    except ValueError:
        return False
    for value in os.getenv('VENUS_TRUSTED_PROXIES', '').split(','):
        try:
            if peer in ipaddress.ip_network(value.strip()):
                return True
        except ValueError:
            continue
    return False


def client_ip(request):
    # A proxy must overwrite/append XFF and be explicitly trusted. Never trust
    # a client-supplied leftmost address. Uvicorn must use --no-proxy-headers.
    peer = request.client.host if request.client else 'unknown'
    if _trusted_proxy(peer):
        chain = [x.strip() for x in request.headers.get('x-forwarded-for', '').split(',') if x.strip()] + [peer]
        for value in reversed(chain):
            try: ipaddress.ip_address(value)
            except ValueError: return peer
            if not _trusted_proxy(value):
                peer = value
                break
    try:
        address = ipaddress.ip_address(peer)
        # Group IPv6 privacy addresses by /64.
        return str(ipaddress.ip_network(str(address) + '/64', strict=False)) if address.version == 6 else str(address)
    except ValueError: return peer


def _public_https_origin(host):
    public = os.getenv('WEBUI_V2_PUBLIC_ORIGIN', '').strip()
    if not public or not host:
        return None
    try:
        origin = normalized_origin(public)
        if origin == normalized_origin('https://' + host):
            return origin
    except ValueError:
        pass
    return None


def _trusted_https_proxy(request):
    proto = request.headers.getlist('x-forwarded-proto')
    return (len(proto) == 1 and proto[0].strip().lower() == 'https'
            and request.client is not None and _trusted_proxy(request.client.host))


def secure_request(request):
    return (request.url.scheme == 'https' or bool(_public_https_origin(request.headers.get('host')))
            or _trusted_https_proxy(request))


def _expected_origin(request):
    scheme = 'https' if secure_request(request) else 'http'
    direct = normalized_origin(scheme + '://' + request.headers.get('host', ''))
    forwarded = request.headers.getlist('x-forwarded-host')
    if len(forwarded) == 1 and _trusted_https_proxy(request):
        # The trusted ingress must overwrite this header. Its public host is
        # authoritative only when it matches the configured external origin.
        public = _public_https_origin(forwarded[0])
        if public:
            return public
    return direct


def require_same_origin(request):
    if request.method in {'GET', 'HEAD', 'OPTIONS'}:
        return
    reason = None
    if request.headers.get('sec-fetch-site') == 'cross-site':
        reason = 'cross-site'
    elif origin := request.headers.get('origin'):
        try:
            actual, expected = normalized_origin(origin), _expected_origin(request)
            if actual != expected:
                fields = [name for name, a, b in zip(('scheme', 'host', 'port'), actual, expected) if a != b]
                reason = 'origin mismatch (' + ', '.join(fields) + ')'
        except ValueError:
            reason = 'invalid-origin'
    if reason:
        path = request.scope.get('path')
        if path in {'/api/model-platform/datasets', '/api/model-platform/predict'}:
            # No visitor identity, raw request headers, or submitted data.
            logging.getLogger('uvicorn.error').warning(
                'Model Plaza request rejected at %s: %s %s (%s)',
                datetime.now(timezone.utc).isoformat(timespec='seconds'), request.method, path, reason)
        raise HTTPException(403, 'Could not verify the origin of this page. Open the workspace directly and try again.',
                            headers={'X-Venus-Error': 'workspace-origin'})
