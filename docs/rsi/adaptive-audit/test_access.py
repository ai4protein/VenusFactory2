from pathlib import Path
import os
import unittest

import paper_access as a


class Rules(unittest.TestCase):
    def test_author_boundary(self):
        allowed = a.ROOT / "questions_fit_00.json"
        hook = a.guard(a.COMMON + (allowed,), folder=a.AUTHOR)
        hook("open", (str(allowed), "rb", os.O_RDONLY))
        hook("open", (a.AUTHOR/"trace.jsonl", "xb", os.O_CREAT|os.O_WRONLY))
        hook("open", (a.d.MODULE/"audit_policy.py", "rb", os.O_RDONLY))
        for obj in (a.SHARDS/"questions_fit_00.json", a.ROOT/"../../../../literature-audit22/projection/p",
                    a.ROOT/"questions_support_00.json", a.SHARDS/"questions_endpoint_01.json",
                    a.CORPUS/"identity/assignment.dat", a.ROOT.parent/"journal-generalization/outcomes.json"):
            with self.assertRaises(PermissionError):
                hook("open", (obj, "rb", os.O_RDONLY))
        for obj in (a.ROOT/"questions_fit_00.json", a.ROOT/"proposal_book.py", a.SUPPORT):
            with self.assertRaises(PermissionError):
                hook("open", (obj, "w", os.O_TRUNC))
        for event in ("socket.connect", "socket.getaddrinfo", "subprocess.Popen", "os.exec"):
            with self.assertRaises(PermissionError):
                hook(event, ())

    def test_spawn_delegation(self):
        got = []
        h = a.guard((), (), None, lambda *v: got.append(v))
        h("subprocess.Popen", ("fake", "args", "cwd", "env"))
        self.assertEqual(got, [("fake", "args", "cwd", "env")])
        with self.assertRaises(ValueError):
            a.guard((), (), a.SHARDS)

    def test_paths_and_pins(self):
        self.assertTrue(a.hexadecimal("9"*64))
        self.assertFalse(a.hexadecimal("0"*65))
        self.assertFalse(a.hexadecimal("b"*63+"G"))
        self.assertFalse(a.hexadecimal(1))
        with self.assertRaises(ValueError):
            a.fixed((a.ROOT/"proposal_book.py", a.ROOT/"proposal_book.py"))
        with self.assertRaises(ValueError):
            a.plain(Path("."))
        with self.assertRaises(ValueError):
            a.phases("unrecognized")


if __name__ == "__main__":
    unittest.main()
