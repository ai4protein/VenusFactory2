"""Synthetic OLE/BIFF8 fixtures. No external workbook is opened."""

import json
from struct import pack, pack_into
import unittest

from verify_rows import check_layout


def _directory(name, entry_type, child, start, size):
    entry = bytearray(128)
    tag = (name + "\0").encode("utf-16-le")
    entry[:len(tag)] = tag
    pack_into("<HBBiii", entry, 64, len(tag), entry_type, 1, -1, -1, child)
    pack_into("<iQ", entry, 116, start, size)
    return bytes(entry)


def _ole(raw, stream="Workbook"):
    # Directory in sector 0, padded Workbook in sectors 1..n, then the FAT.
    n = max(8, (len(raw) + 511) // 512)
    nf = (n + 127) // 127
    if nf > 109:
        raise ValueError("Fixture would need an external DIFAT")
    head = bytearray(512)
    head[:8] = bytes.fromhex("d0cf11e0a1b11ae1")
    pack_into("<5H", head, 24, 0x3E, 3, 0xFFFE, 9, 6)
    pack_into("<9i", head, 40, 0, nf, 0, 0, 4096, -2, 0, -2, 0)
    pack_into("<109i", head, 76, *range(n + 1, n + nf + 1), *([-1] * (109 - nf)))
    directory = _directory("Root Entry", 5, 1, -2, 0)
    directory += _directory(stream, 2, -1, 1, n * 512)
    entries = [-2, *range(2, n + 1), -2] + [-3] * nf
    entries.extend([-1] * (128 * nf - len(entries)))
    fat = pack("<%di" % len(entries), *entries)
    return bytes(head) + directory.ljust(512, b"\0") + raw.ljust(n * 512, b"\0") + fat


def _record(code, payload=b""):
    return pack("<HH", code, len(payload)) + payload


def _bof(kind, version=0x0600):
    return _record(0x0809, pack("<HHHHII", version, kind, 0, 0, 0, 0))


_END = _record(10)


def _sheet(end, cells, version=0x0600):
    dims = _record(0x0200, pack("<IIHHH", 0, end, 0, 3, 0))
    return _bof(0x0010, version) + dims + cells + _END


def _book(*sheets, extra=b"", kind=0):
    def declaration(i, start):
        # The second worksheet is hidden. Never return either sheet name.
        name = b"Hidden" if i else b"First"
        return _record(0x0085, pack("<IBBBB", start, int(i > 0), kind, len(name), 0) + name)
    head = _bof(5) + extra
    pos = len(head) + len(_END) + sum(len(declaration(i, 0)) for i in range(len(sheets)))
    for i, sheet in enumerate(sheets):
        head += declaration(i, pos)
        pos += len(sheet)
    return head + _END + b"".join(sheets)


def _rk(row, col=0):
    return _record(0x027E, pack("<HHHI", row, col, 0, 2))


class LayoutTest(unittest.TestCase):
    def test_full_worksheet_boundary(self):
        header = _record(0x00FD, pack("<HHHI", 0, 0, 0, 0))
        cells = header + b"".join(map(_rk, range(1, 65536)))
        info = check_layout(_ole(_book(_sheet(65536, cells))))
        self.assertEqual(info["sheets"], 1)
        self.assertEqual(info["header_rows"], 1)
        self.assertEqual(info["data_rows"], 65535)
        self.assertEqual(info["gaps"], 0)
        self.assertEqual(info["max_row"], 65535)
        self.assertEqual(info["records"], 65536 + 6)
        self.assertEqual(info["layout"][0]["dimensions"], [0, 65536, 0, 3])

    def test_blank_cells_and_other_columns_do_not_count(self):
        blank = _record(0x0201, pack("<HHH", 2, 0, 1))
        blanks = _record(0x00BE, pack("<HHHHH", 3, 0, 0, 0, 1))
        pair = _record(0x00BD, pack("<HHHIHIH", 5, 0, 0, 2, 0, 2, 1))
        numeric = _record(0x0203, pack("<HHHd", 1, 0, 0, 0.0))
        cells = _rk(0) + numeric + blank + blanks + _rk(4, 2) + pair
        row = check_layout(_ole(_book(_sheet(7, cells))))
        self.assertEqual((row["data_rows"], row["gaps"], row["max_row"]), (2, 4, 5))

    def test_multiple_sheets_and_opaque_strings(self):
        # Shared-string indices and formulas are neither fetched nor evaluated.
        label = _record(0x00FD, pack("<HHHI", 0, 0, 0, 999))
        formula = _record(6, pack("<HH", 1, 0) + bytes(18))
        encoded = _ole(_book(_sheet(2, label + formula), _sheet(3, _rk(0) + _rk(2))))
        info = check_layout(encoded)
        self.assertEqual((info["sheets"], info["header_rows"], info["data_rows"]), (2, 2, 2))
        self.assertEqual((info["max_row"], info["gaps"]), (2, 1))
        self.assertNotIn("Hidden", json.dumps(info))
        self.assertNotIn("First", json.dumps(info))

    def test_empty_or_missing_header(self):
        for sheet, expected in ((_sheet(0, b""), (-1, 0, 0)),
                                (_sheet(4, _rk(1) + _rk(3)), (3, 2, 1))):
            info = check_layout(_ole(_book(sheet)))
            self.assertEqual(info["header_rows"], 0)
            self.assertEqual((info["max_row"], info["data_rows"], info["gaps"]), expected)

    def test_encrypted_unsupported_or_damaged(self):
        good = _sheet(2, _rk(0) + _rk(1))
        bad = (
            b"not a workbook",
            _ole(_book(good), "EncryptedPackage"),
            _ole(_book(good, extra=_record(0x002F, bytes(6)))),
            _ole(_book(good, kind=2)),
            _ole(_book(_sheet(1, _rk(0), version=0x0500))),
            _ole(_book(_sheet(65537, _rk(1)))),
            _ole(_book(_sheet(2, _rk(2)))),
            _ole(_book(_sheet(2, _rk(1) + _rk(1)))),
            _ole(_book(_sheet(2, _record(0x027E, b"short")))),
            _ole(_book(_sheet(3, _record(0x00BD, bytes(18))))),
            _ole(_book(_bof(0x0010) + _END)),
            _ole(_book(good[:-4])),
            _ole(_book(good) + good),
            _ole(_book(good))[:-512],
        )
        for i, data in enumerate(bad):
            with self.subTest(index=i), self.assertRaises(ValueError):
                check_layout(data)


if __name__ == "__main__":
    unittest.main()
