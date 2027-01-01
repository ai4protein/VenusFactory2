"""The citation screen must not select a version of Scientist's implementation."""
import builtins
from copy import deepcopy
from pathlib import Path
import runpy
from unittest import TestCase
from unittest.mock import patch

import deposit_history as prior


class Scope(TestCase):
    def test_import_only_metadata(self):
        original = builtins.__import__
        seen = []

        def restrict(name, *args, **kwargs):
            seen.append(name)
            if name.startswith("agent.") or name in {"access_opportunities", "access_forecast", "agent"}:
                raise AssertionError("unexpected strategy dependency")
            return original(name, *args, **kwargs)

        with patch.object(builtins, "__import__", restrict):
            for name in ("deposit_sample.py", "deposit_history.py"):
                runpy.run_path(str(Path(__file__).with_name(name)))
        self.assertIn("text_fields", seen)
        self.assertIn("deposit_history", seen)

    def test_duplicate_article_and_journal(self):
        sizes = prior.intake.screen.MINIMUM
        counts = dict(sizes=sizes, journals=sum(sizes.values()), articles=sum(sizes.values())*8)
        assigned = {role: [dict(group=prior.order("group", role, i),
                               works=[prior.order("record", role, i, j) for j in range(8)]) for i in range(n)]
                    for role, n in sizes.items()}
        prior.validate(assigned, counts)
        for k in ("group", "works"):
            copy = deepcopy(assigned)
            copy["fit"][0][k] = copy["text"][0][k]
            self.assertRaises(ValueError, prior.validate, copy, counts)
        copy = deepcopy(assigned)
        copy["fit"][1]["works"][1] = copy["fit"][1]["works"][0]
        self.assertRaises(ValueError, prior.validate, copy, counts)
