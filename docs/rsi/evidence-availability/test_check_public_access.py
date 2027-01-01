import os
from pathlib import Path
from unittest import TestCase

import check_public_access as public
from test_access_score import exercise


class Public(TestCase):
    def test_protection(self):
        for name in ("subprocess.Popen", "socket.connect", "os.system", "socket.getaddrinfo"):
            with self.assertRaises(PermissionError):
                public.restrict(name, ())
        for target, flags in ((public.BASE.parent/"private", os.O_RDONLY),
                              (public.HERE/"unknown.txt", os.O_WRONLY),
                              (public.HERE/"trial", os.O_TRUNC)):
            with self.assertRaises(PermissionError):
                public.restrict("open", (target, "rb", flags))
        public.restrict("open", (Path(__file__).resolve(), "rb", os.O_RDONLY))

    def test_reconcile_summaries(self):
        _, data, _, _ = exercise()
        public.arithmetic(data, 1)
        for key in ("actions", "horizons", "changes", "cells"):
            edited = data.copy()
            edited[key] = b"".join(edited[key].splitlines(keepends=True)[:-1])
            with self.subTest(table=key), self.assertRaises(ValueError):
                public.arithmetic(edited, 1)
