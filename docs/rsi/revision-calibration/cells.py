"""Selective BIFF8 projection for the fixed two-column screening supplement.

The caller puts screening-frame and the pinned xlrd wheel on sys.path.
The OLE container and complete input bytes are necessarily read. Only the
requested cells' payloads are interpreted. The caller authorizes the rows.
"""

from hashlib import sha256
from struct import pack, unpack, unpack_from

from verify_rows import _cell, _CELLS, _records, _workbook


_PIN = "28287cd25b1af0c1fdc36457cd6de2bb127c995dcbe3b66932ca5a2f92f46b4c"
_SST, _CONTINUE, _BOUND = 0x00FC, 0x003C, 0x0085
_RK, _LABELSST, _DIM = 0x027E, 0x00FD, 0x0200


def _need(ok):
    if not ok:
        raise ValueError


def _open(raw):
    _need(type(raw) is bytes and sha256(raw).hexdigest() == _PIN)
    stream = _workbook(raw)
    table = offset = None
    previous = None
    for code, body, end in _records(stream, 0, len(stream), 0x0005):
        _need(previous != _SST or code != _CONTINUE)
        previous = code
        if code == _BOUND:
            _need(offset is None and len(body) >= 8 and body[5] == 0)
            offset, = unpack_from("<I", body)
        elif code == _SST:
            _need(table is None and len(body) == 84)
            table = body
    _need(table is not None and end <= offset < len(stream))
    return table, _sheet(stream, offset)


def _sheet(stream, offset):
    dimensions = False
    for code, body, _ in _records(stream, offset, len(stream), 0x0010):
        if code == _DIM:
            _need(not dimensions and len(body) == 14)
            _need(unpack_from("<IIHH", body) == (0, 65536, 0, 2))
            dimensions = True
        elif code in _CELLS:
            row, col, end = _cell(code, body)
            _need(dimensions and col == end and col in (0, 1))
            _need(code == (_RK if row and col == 0 else _LABELSST))
            yield row, col, body


def _identifier(body):
    bits, = unpack_from("<i", body, 6)
    if bits & 2:
        value = bits >> 2
    else:
        value, = unpack("<d", pack("<II", 0, bits & 0xFFFFFFFC))
    scale = 100 if bits & 1 else 1
    _need(0 < value < 10**9 * scale and value % scale == 0)
    return str(int(value) // scale)


def numbers(raw: bytes) -> dict[str, int]:
    """Read only column-zero data cells. Leave the entire SST uninterpreted."""
    try:
        _, sheet = _open(raw)
        result = {}
        seen = set()
        for row, col, body in sheet:
            if col == 0 and row:
                key = _identifier(body)
                _need(row not in seen and key not in result)
                seen.add(row)
                result[key] = row
        _need(len(result) == 65535)
        return result
    except Exception:
        pass
    raise ValueError("Screening identifier verification failed")


def _strings(table, wanted):
    # XLUnicodeRichExtendedString. Skip unrequested text and formatting
    # using byte counts only. No string continuation is needed in this file.
    _, unique = unpack_from("<II", table)
    _need(max(wanted) < unique)
    result = {}
    pos = 8
    for i in range(max(wanted) + 1):
        count, flags = unpack_from("<HB", table, pos)
        _need(not flags & ~0x0D)
        pos += 3
        runs = extra = 0
        if flags & 8:
            runs, = unpack_from("<H", table, pos)
            pos += 2
        if flags & 4:
            extra, = unpack_from("<I", table, pos)
            pos += 4
        end = pos + count * (1 + (flags & 1))
        following = end + 4 * runs + extra
        _need(following <= len(table))
        if i in wanted:
            encoding = "utf-16le" if flags & 1 else "latin-1"
            text = bytes(table[pos:end]).decode(encoding)
            _need(text.strip())
            result[i] = text
        pos = following
    return result


def project(raw: bytes, rows: set[int]) -> tuple[str, dict[int, str | int]]:
    """Resolve the second header and just the authorized second-column cells."""
    try:
        _need(type(rows) is set and rows)
        allowed = rows.copy()
        _need(all(type(i) is int and 1 <= i <= 65535 for i in allowed))
        allowed.add(0)
        table, sheet = _open(raw)
        refs = {}
        for row, col, body in sheet:
            if col == 1 and row in allowed:
                _need(row not in refs)
                refs[row], = unpack_from("<I", body, 6)
        _need(refs.keys() == allowed)
        strings = _strings(table, set(refs.values()))
        header = strings[refs.pop(0)]
        return header, {row: strings[index] for row, index in refs.items()}
    except Exception:
        pass
    raise ValueError("Screening judgment projection failed")
