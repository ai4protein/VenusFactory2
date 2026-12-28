"""Synthetic OLE and BIFF8 fixtures for selective cell projection."""

from hashlib import sha256
from struct import pack, pack_into, unpack
import unittest
from unittest.mock import patch

import cells


def _entry(name, kind, child, start, size):
    data = bytearray(128)
    title = (name + "\0").encode("utf-16le")
    data[:len(title)] = title
    pack_into("<HBBiii", data, 64, len(title), kind, 1, -1, -1, child)
    pack_into("<iQ", data, 116, start, size)
    return data


def _ole(stream):
    # Regular 512-byte sectors. All FAT references fit the header DIFAT.
    sectors = max(8, (len(stream) + 511) // 512)
    stream = stream.ljust(sectors * 512, b"\0")
    count = (sectors + 1 + 126) // 127
    header = bytearray(512)
    header[:8] = bytes.fromhex("d0cf11e0a1b11ae1")
    pack_into("<5H", header, 24, 62, 3, 0xFFFE, 9, 6)
    pack_into("<9i", header, 40, 0, count, count, 0, 4096, -2, 0, -2, 0)
    pack_into("<109i", header, 76, *range(count), *([-1] * (109 - count)))
    fat = [-3] * count + [-2] + list(range(count + 2, count + 1 + sectors)) + [-2]
    table = pack("<%di" % len(fat), *fat).ljust(512 * count, b"\xff")
    root = _entry("Root Entry", 5, 1, -2, 0)
    book = _entry("Workbook", 2, -1, count + 1, len(stream))
    return bytes(header) + table + root + book + bytes(256) + stream


def _record(code, payload=b""):
    return pack("<HH", code, len(payload)) + payload


def _start(kind):
    return _record(0x0809, pack("<HH", 0x0600, kind) + bytes(12))


def _text(row, col, index):
    return _record(0x00FD, pack("<HHHI", row, col, 0, index))


def _number(row, code):
    return _record(0x027E, pack("<HHHI", row, 0, 0, code))


def _make(records, header=1):
    # The unpaired UTF-16 surrogate at index 2 must never be decoded for
    # authorized indices 1, 3, 4. The final entry pads the SST to 84 bytes.
    strings = (pack("<HB", 4, 0) + b"pmid" +
               pack("<HB", 8, 0) + b"Decision" +
               pack("<HB", 1, 1) + b"\x00\xd8" +
               pack("<HB", 3, 1) + "yes".encode("utf-16le") +
               pack("<HB", 2, 0) + b"no")
    pad = 84 - 8 - len(strings) - 3
    sst = pack("<II", 65537, 6) + strings + pack("<HB", pad, 0) + b"x" * pad
    eof = _record(0x000A)
    prefix = _start(5) + _record(0x00FC, sst)
    bound = _record(0x0085, pack("<IBBBB", len(prefix) + 13 + len(eof), 0, 0, 1, 0) + b"S")
    dim = _record(0x0200, pack("<IIHHH", 0, 65536, 0, 2, 0))
    sheet = _start(0x0010) + dim + _text(0, 0, 0) + _text(0, 1, header)
    return _ole(prefix + bound + eof + sheet + records + eof)


def _pin(raw):
    return patch.object(cells, "_PIN", sha256(raw).hexdigest())


class TestCells(unittest.TestCase):
    def test_complete_roster_never_uses_strings(self):
        # Include scaled and high-word floating-point RK representations.
        floating = unpack("<II", pack("<d", 2.0))[1]
        values = {1: (100 << 2) | 3, 2: floating}
        raw = _make(b"".join(_number(i, values.get(i, (i << 2) | 2)) + _text(i, 1, 2)
                             for i in range(1, 65536)))
        with _pin(raw), patch.object(cells, "_strings", side_effect=AssertionError):
            self.assertEqual(cells.numbers(raw), {str(i): i for i in range(1, 65536)})

    def test_only_selected_values(self):
        raw = _make(_number(1, 0) + _text(1, 1, 2) + _text(2, 1, 3) +
                    _text(3, 1, 0xFFFFFFFF) + _text(4, 1, 3) + _text(65535, 1, 4))
        wanted = {2, 4, 65535}
        with _pin(raw), patch.object(cells, "_identifier", side_effect=AssertionError):
            self.assertEqual(cells.project(raw, wanted),
                             ("Decision", {2: "yes", 4: "yes", 65535: "no"}))
        self.assertEqual(wanted, {2, 4, 65535})

    def test_invalid_selected_values_and_redaction(self):
        for records in (b"", _text(1, 1, 2), _text(1, 1, 100), _text(1, 1, 4) * 2):
            raw = _make(records)
            with _pin(raw), self.assertRaises(ValueError) as exc:
                cells.project(raw, {1})
            self.assertEqual(str(exc.exception), "Screening judgment projection failed")
            self.assertIsNone(exc.exception.__context__)

    def test_reject_bad_whitelists_before_reading(self):
        with patch.object(cells, "_open") as reader:
            for rows in (set(), {True}, {1.0}, {0}, {65536}, {-1}, [1], {2, 0}):
                with self.assertRaises(ValueError):
                    cells.project(b"", rows)
            reader.assert_not_called()

    def test_pin_and_malformed_container(self):
        raw = _make(_text(1, 1, 3))
        with self.assertRaises(ValueError):
            cells.project(raw, {1})
        with _pin(b"invalid"), self.assertRaises(ValueError):
            cells.numbers(b"invalid")

    def test_duplicate_incomplete_or_fractional_ids(self):
        # Every invalid full-length case would otherwise pass the row count.
        tail = b"".join(_number(i, (i << 2) | 2) for i in range(2, 65536))
        for first in (b"", _number(1, 10), _number(2, 6),
                      _number(1, (101 << 2) | 3), _number(1, 6) * 2):
            raw = _make(first + tail)
            with _pin(raw), self.assertRaises(ValueError):
                cells.numbers(raw)


if __name__ == "__main__":
    unittest.main()
