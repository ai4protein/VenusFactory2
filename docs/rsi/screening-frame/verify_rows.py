"""Count first-column cell records without interpreting workbook contents.

The caller supplies the pinned xlrd wheel on sys.path. Only its OLE
container reader is used. This checker supports little-endian OLE v3
with a single unencrypted BIFF8 Workbook and ordinary worksheet streams.
It does not parse strings, formulas, sheet names or cell values.
Occupancy is structural and cannot certify identifier validity, uniqueness,
or that a stored string or formula displays a nonempty value.
"""

from io import StringIO
from struct import unpack_from

from xlrd.compdoc import CompDoc


_BOF, _EOF, _FILEPASS = 0x0809, 0x000A, 0x002F
_BOUND, _DIM = 0x0085, 0x0200
_BLANK, _MULBLANK, _MULRK = 0x0201, 0x00BE, 0x00BD
# Byte sizes include the row, column and format index. For variable-size
# records we only require the fixed prefix, skipping every payload.
_FIXED = {_BLANK: 6, 0x0203: 14, 0x0205: 8, 0x027E: 10, 0x00FD: 10}
_PREFIX = {0x0006: 22, 0x0204: 9, 0x00D6: 9}
_CELLS = set(_FIXED) | set(_PREFIX) | {_MULBLANK, _MULRK}
_OLD = {0, 1, 2, 3, 4, 5, 9, 0x0202, 0x0206, 0x0209, 0x0406, 0x0409}


def _require(ok):
    if not ok:
        raise ValueError("Unsupported or malformed BIFF8 workbook layout")


def _workbook(data):
    _require(type(data) is bytes and len(data) >= 512 and len(data) % 512 == 0)
    _require(data[:8] == bytes.fromhex("d0cf11e0a1b11ae1"))
    _require(unpack_from("<4H", data, 26) == (3, 0xFFFE, 9, 6))
    log = StringIO()
    try:
        ole = CompDoc(data, logfile=log)
        # Inspect container directory metadata only. Never open other streams.
        root = [ole.dirlist[i] for i in ole.dirlist[0].children]
        _require(not any(d.name.lower() in ("encryptioninfo", "encryptedpackage", "book")
                         for d in root))
        stream, = (d for d in root if d.name.lower() == "workbook" and d.etype == 2)
        _require(0 < stream.tot_size <= len(data))
        raw = ole.get_named_stream("Workbook")
        _require(len(raw) == stream.tot_size and not log.tell())
    except Exception:
        # Hide container diagnostics, which may include strings from the file.
        raise ValueError("Unsupported or malformed OLE container") from None
    return memoryview(raw)


def _records(raw, offset, limit, kind):
    """Walk exactly one bounded BIFF8 substream, including BOF and EOF."""
    first = True
    while offset < limit:
        _require(offset + 4 <= limit)
        code, size = unpack_from("<HH", raw, offset)
        offset += 4
        _require(size <= 8224 and offset + size <= limit)
        _require(code not in _OLD and code != _FILEPASS)
        body = raw[offset:offset + size]
        offset += size
        if first:
            _require(code == _BOF and size == 16)
            _require(unpack_from("<HH", body) == (0x0600, kind))
            first = False
        else:
            _require(code != _BOF)
        yield code, body, offset
        if code == _EOF:
            _require(size == 0)
            return
    raise ValueError("Missing BIFF8 end of stream")


def _cell(code, body):
    if code in _FIXED:
        _require(len(body) == _FIXED[code])
    elif code in _PREFIX:
        _require(len(body) >= _PREFIX[code])
    else:
        _require(len(body) >= 10)
    row, left = unpack_from("<HH", body)
    right = left
    if code in (_MULRK, _MULBLANK):
        width = 6 if code == _MULRK else 2
        right, = unpack_from("<H", body, len(body) - 2)
        _require(right > left and len(body) == 6 + width * (right - left + 1))
    _require(right < 256)
    return row, left, right


def _sheet(raw, start, limit):
    dims = None
    occupied = set()
    seen = set()
    records = 0
    for code, body, end in _records(raw, start, limit, 0x0010):
        records += 1
        _require(code != _BOUND)
        if code == _DIM:
            _require(len(body) == 14 and dims is None)
            dims = unpack_from("<IIHH", body)
            top, stop, left, right = dims
            _require(top <= stop <= 65536 and left <= right <= 256)
        elif code in _CELLS:
            _require(dims is not None)
            row, first, last = _cell(code, body)
            formatted_only = code in (_BLANK, _MULBLANK)
            if not formatted_only:
                _require(top <= row < stop and left <= first <= last < right)
            if first == 0:
                _require(row not in seen)
                seen.add(row)
                if not formatted_only:
                    occupied.add(row)
    _require(dims is not None and not any(raw[end:limit]))
    header = int(0 in occupied)
    n = len(occupied) - header
    return dict(dimensions=list(dims), records=records, header_rows=header,
                data_rows=n, gaps=max(0, stop - 1) - n, max_row=max(occupied, default=-1))


def check_layout(data: bytes) -> dict:
    """Count all worksheets, including hidden ones, in physical order.

    Dimensions use inclusive starts and exclusive ends for rows then columns.
    Row zero is reserved as a header on each sheet. Gaps count unoccupied
    column-zero positions from row one to the declared end of that sheet.
    max_row is the highest occupied zero-based row, or -1 for no occupied row.
    """
    raw = _workbook(data)
    offsets = []
    records = 0
    for code, body, end in _records(raw, 0, len(raw), 0x0005):
        records += 1
        _require(code not in _CELLS and code != _DIM)
        if code == _BOUND:
            _require(len(body) >= 8)
            start, visibility, kind = unpack_from("<IBB", body)
            _require(visibility <= 2 and kind == 0)
            offsets.append(start)
    offsets.sort()
    _require(offsets and len(set(offsets)) == len(offsets))
    _require(end <= offsets[0] and offsets[-1] < len(raw))
    _require(not any(raw[end:offsets[0]]))
    layout = [_sheet(raw, start, stop) for start, stop in
              zip(offsets, offsets[1:] + [len(raw)], strict=True)]
    totals = {key: sum(sheet[key] for sheet in layout)
              for key in ("header_rows", "data_rows", "gaps", "records")}
    totals["records"] += records
    return dict(sheets=len(layout), max_row=max(s["max_row"] for s in layout),
                layout=layout, **totals)
