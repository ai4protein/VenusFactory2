"""Bounded range transfer for release assets with a known size and digest."""
from concurrent.futures import ThreadPoolExecutor
from http.client import IncompleteRead
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen


class RangeIgnored(Exception):
    pass


def fill_ranges(url, path, headers, start, size, block_size, update):
    def full(response):
        length = response.headers.get('Content-Length')
        if length is not None and int(length) != size:
            raise ValueError('Full asset response has the wrong size')
        count = 0
        with path.open('wb') as target:
            while chunk := response.read(min(1024 * 1024, size - count + 1)):
                count += len(chunk)
                if count > size:
                    raise ValueError('Full asset response exceeded the official size')
                target.write(chunk)
                update(count)
        if count != size:
            raise OSError('Incomplete full asset response')

    def read(offset, source_url, *, allow_full=False):
        end = min(offset + block_size, size) - 1
        requested = {**headers, 'Range': f'bytes={offset}-{end}'}
        for attempt in range(3):
            try:
                response = urlopen(Request(source_url, headers=requested), timeout=30)
                if allow_full and response.status == 200:
                    return response, url  # Caller streams this single full body outside the range retry loop.
                with response:
                    if response.status == 200:
                        raise RangeIgnored()
                    if response.status != 206 or response.headers.get('Content-Range') != f'bytes {offset}-{end}/{size}':
                        raise ValueError('Invalid release asset range or total size')
                    length = end - offset + 1
                    data = response.read(length + 1)
                    if len(data) > length:
                        raise ValueError('Range exceeded the requested length')
                    if len(data) != length:
                        raise OSError('Incomplete release asset range')
                    redirected = response.geturl()
                    if not redirected.startswith('https://'):
                        raise ValueError('Release asset redirect must use HTTPS')
                    return data, redirected
            except HTTPError as exc:
                exc.close()
                if exc.code in (401, 403) and source_url != url:
                    source_url = url  # Renew an expired short-lived asset redirect.
                elif exc.code not in (408, 500, 502, 503, 504):
                    raise
                if attempt == 2:
                    raise
            except (OSError, IncompleteRead):
                if attempt == 2:
                    raise
            time.sleep(attempt + 1)

    if start == size:
        return size  # The caller will verify the complete partial before publishing it.
    first, redirected = read(start, url, allow_full=True)
    if not isinstance(first, bytes):
        with first:
            full(first)
        return size
    count = start
    try:
        with path.open('ab') as target, ThreadPoolExecutor(max_workers=4) as pool:
            target.write(first)
            count += len(first)
            update(count)
            # Limit both buffered data and pending requests. Append only a verified contiguous prefix.
            while count < size:
                offsets = range(count, min(size, count + 4 * block_size), block_size)
                batch = [pool.submit(read, offset, redirected) for offset in offsets]
                for piece in batch:
                    data, redirected = piece.result()
                    target.write(data)
                    count += len(data)
                    update(count)
    except RangeIgnored:
        # Some endpoints stop honoring ranges. Restart with the normal complete response.
        with urlopen(Request(url, headers=headers), timeout=30) as response:
            if response.status != 200:
                raise ValueError('Release asset did not provide a complete response')
            full(response)
    return size
