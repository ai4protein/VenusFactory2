"""Bounded name resolution for online searches with known regional outages.

Only explicit tool requests need this check. Catalog listings, health checks
and local mode remain offline. The resolver never receives a user's query.
"""
from concurrent.futures import ThreadPoolExecutor, TimeoutError
import os
import socket
from threading import Lock

_HOSTS = {'query_duckduckgo': 'duckduckgo.com', 'query_hugging_face': 'huggingface.co'}
_pool = ThreadPoolExecutor(max_workers=len(_HOSTS), thread_name_prefix='search-dns')
_lock = Lock()
_pending = {}


class SearchSourceUnavailable(Exception):
    """The API can reject this request before allocating a job."""


def _resolves(host):
    # One lookup per host at a time. A stalled resolver cannot fill the
    # executor queue, and a retry after a failed lookup checks DNS again.
    with _lock:
        future = _pending.get(host)
        if future is None or future.done():
            future = _pool.submit(socket.getaddrinfo, host, 443, type=socket.SOCK_STREAM)
            _pending[host] = future
    try:
        return bool(future.result(timeout=2))
    except (OSError, TimeoutError):
        return False


def check_source(card):
    """Return an actionable temporary state without overriding operator policy."""
    name = card['id'].removeprefix('tool:')
    host = _HOSTS.get(name)
    if not host or card['runtime_mode'] != 'online' or not card['available']:
        return card
    # A configured endpoint or proxy may perform its own resolution.
    if name == 'query_hugging_face' and os.getenv('HF_ENDPOINT'):
        return card
    from requests.utils import get_environ_proxies
    proxies = get_environ_proxies('https://' + host)
    if proxies.get('https') or proxies.get('all') or _resolves(host):
        return card
    return {**card, 'available': False, 'disabled_reason': 'source_unreachable'}
