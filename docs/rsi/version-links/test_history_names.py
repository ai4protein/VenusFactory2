"""The historical survey must not substitute its inventory for the schema probe."""
import sys
from types import ModuleType
import unittest
from unittest.mock import patch

import history


class HistoryNames(unittest.TestCase):
    def test_restore_module_bindings(self):
        for populated in (False,True):
            for interrupt in (False,True):
                previous = ModuleType("inventory")
                def load_history():
                    self.assertNotIn("inventory",sys.modules)
                    self.assertNotIn("history",sys.modules)
                    sys.path.insert(0,"older_archive")
                    sys.modules["inventory"] = ModuleType("old_inventory")
                    sys.modules["history"] = ModuleType("old_history")
                    if interrupt:
                        raise ValueError("interrupted")
                    return "ok"

                module = ModuleType("historical")
                module.load_history = load_history
                with (patch.dict(sys.modules),patch.object(history,"read"),
                      patch.object(history.importlib.util,"spec_from_file_location"),
                      patch.object(history.importlib.util,"module_from_spec",return_value=module)):
                    saved = sys.path[:]
                    if populated:
                        sys.modules["inventory"] = previous
                    else:
                        sys.modules.pop("inventory",None)
                    if interrupt:
                        with self.assertRaises(ValueError):
                            history._previous()
                    else:
                        self.assertEqual(history._previous(),"ok")
                    self.assertIs(sys.modules["history"],history)
                    self.assertEqual(sys.path,saved)
                    if populated:
                        self.assertIs(sys.modules["inventory"],previous)
                    else:
                        self.assertNotIn("inventory",sys.modules)
