"""Tests use throwaway directories, projected fixtures and artificial labels only."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from availability import pack, sha
import access_assessment as study
from test_access_inputs import examples, limited


class Prevention(TestCase):
    def test_no_release_without_decision_replay(self):
        with TemporaryDirectory() as folder:
            missing = Path(folder).resolve()/"absent.lock"
            with (patch.object(study, "CHECKED", missing), patch.object(study.inputs, "extract") as get,
                  self.assertRaises(ValueError)):
                study.release("9"*64, True)
            get.assert_not_called()

    def test_early_exit_during_validation(self):
        with (patch.object(study, "verified", side_effect=ValueError("incomplete")),
              patch.object(study.inputs, "extract") as get, self.assertRaisesRegex(ValueError, "incomplete")):
            study.release("8"*64, False)
        get.assert_not_called()
        with self.assertRaises(ValueError):
            study.run(["--record", "replace", "1"*64])

    def test_boundary(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()/"records"
            root.mkdir()
            with patch.dict(os.environ, {"VF2_ACCESS_CACHE": str(root)}):
                hook = study.boundary([study.CHECKED], study.archive.directory())
                for name in (root/"pages"/"test", root/"teaching.json", root.parent/"unrelated",
                             study.X, study.Y, study.DECISIONS, study.archive.directory()/"notes.json"):
                    with self.assertRaises(PermissionError):
                        hook("open", (name, "r", os.O_RDONLY))
                hook("open", (study.archive.directory()/"text-0001.z", "r", os.O_RDONLY))
                hook("open", (study.CHECKED, "wb", os.O_WRONLY))
                for name in ("subprocess.Popen", "socket.connect", "os.system", "os.exec"):
                    with self.assertRaises(PermissionError):
                        hook(name, ())

    def test_stale_request(self):
        assignment, articles, training, inventory = examples()
        capture = study.inputs.extract
        def generate(a, r, *, release):
            return capture(a, r, release=release, stream=lambda rows: limited(rows, release))
        with patch.object(study.inputs, "extract", side_effect=generate):
            prepared = study.inputs.assemble(assignment, inventory, articles, training)
        self.assertNotIn(b"coverage29-", prepared)
        self.assertNotIn(b"hasSuppl", prepared)
        self.assertNotIn(b"inEPMC", prepared)
        data = dict(development=training)
        result, log = study.training.evaluate(training)
        self.assertFalse(result["sufficient"])
        bad = dict(result, protocol=sha(pack(log)), evidence="0"*64)
        with self.assertRaises(ValueError):
            study.messages([], "1"*64, data, bad)

    def test_refuse_incomplete_manifest(self):
        data = dict(tasks={"supplements": [1], "text": [1]})
        frozen = dict(records=dict(supplements=[], text=[]), observed="x", summary={})
        with (patch.object(study, "document", side_effect=[dict(choices="x"), frozen]),
              patch.object(study, "masked", return_value=(data, None, [])),
              patch.object(study.training, "eligibility") as release, self.assertRaises(ValueError)):
            study.verified("9"*64, original=True)
        release.assert_not_called()
