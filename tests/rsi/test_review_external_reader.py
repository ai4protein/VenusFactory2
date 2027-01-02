"""The new sample may change categories, without changing the request or parsing rules."""
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest


HERE = Path(__file__).resolve().parents[2]/"docs/rsi/revision-external"
spec = importlib.util.spec_from_file_location("revision_external_reader", HERE/"intake.py")
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)


class ReaderTests(unittest.TestCase):
    def test_scoped_sources(self):
        files = reader.files()
        self.assertIn(b'SUBJECTS = ("immunology", "plant_biology")', files["source.py"])
        self.assertEqual(reader.sha(files["receipts.py"]), reader.PINS["receipts.py"])
        self.assertRaises(ValueError, reader.rename, b"bioinformatics", (0, 0, 0))
        self.assertRaises(ValueError, reader.read, HERE/"intake.py", "0"*64)

    def test_no_overwrite_or_extra_module(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            pins = reader.build(root)
            self.assertEqual(pins, reader.build(root, True))
            self.assertRaises(ValueError, reader.build, root)
            extra = root/reader.STUDY/"shadow.py"
            extra.write_text("", encoding="utf8")
            self.assertRaises(ValueError, reader.build, root, True)

    def test_copy_drift(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            reader.build(root)
            (root/reader.STUDY/"receipts.py").write_text("", encoding="utf8")
            self.assertRaises(ValueError, reader.build, root, True)
        self.assertRaises(ValueError, reader.build, HERE)
