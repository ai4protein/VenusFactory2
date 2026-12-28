"""Synthetic sampling checks. No public API calls."""
from io import BytesIO
from unittest import TestCase, mock
from zipfile import ZipFile
import inventory as c


def fake(raw):
    stream = BytesIO()
    with ZipFile(stream, "w") as tmp:
        tmp.writestr(c.INDEX, raw)
    return stream.getvalue()


class Sampling(TestCase):
    def test_reader_works_with_no_outcome_member(self):
        archive = fake(b"12\tHeader\tContent\n")
        with mock.patch.object(c, "SHA", c.digest(archive)):
            self.assertEqual(c.records(archive), [["12", "Header", "Content"]])
            with self.assertRaises(ValueError):
                c.records(archive+b"x")

    def test_bad_record(self):
        for b in (b"0\tx\ty", b"01\tx\ty", b"2\tx", b"1\tx\ty\n1\ta\tb", b""):
            sample = fake(b)
            with mock.patch.object(c, "SHA", c.digest(sample)), self.assertRaises(ValueError):
                c.records(sample)

    def test_all_duplicate_edges(self):
        rows = [("1", "Match ", "1"), ("2", "match!", "2"), ("3", "3", " 2."),
                ("4", "Empty", "-"), ("5", "old id", "5"), ("6", "Seen?", "6"),
                ("7", "New", "7")]
        keep, removed = c.include(rows, ({"2", "5"}, {"seen", "match"}))
        self.assertEqual(keep, ["7"])
        self.assertEqual(removed, dict(duplicate=3, empty=1, previous_id=1, previous_heading=1))

    def test_missing_and_opaque(self):
        rows = [(str(i), "a", "b") for i in range(1, 6)]
        got = {"1": (1995, "a"), "3": (1999, "b"), "4": (1996, "a")}
        self.assertEqual(c.group(rows, ["1", "3", "4", "5"], got),
                         [[1995, 0], None, [1999, 1], [1996, 0], None])
        for bad in ({"5": (2000, "x")}, {"1": (True, "x")}, {"1": (2000, "")}):
            with self.assertRaises(ValueError):
                c.group(rows, ["1"], bad)

    def test_request_failure_is_sanitized(self):
        events = []
        with mock.patch.object(c, "build_opener", side_effect=ValueError("private")):
            with self.assertRaises(RuntimeError) as thrown:
                c.get("test", "private", "pin", events.append)
        self.assertNotIn("private", str(thrown.exception) + str(events))
        self.assertEqual([e["state"] for e in events], ["begin", "failed"])
