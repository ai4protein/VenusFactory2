"""Run the transfer checks in a separate interpreter without network access."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
STUDY = ROOT/"docs/rsi/mention-review"

RUN = """
from pathlib import Path
import sys
import unittest


def offline(event, args):
    if event.startswith(("socket.", "urllib.Request", "subprocess.")):
        raise PermissionError("Offline checks only")


sys.addaudithook(offline)
root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root))
suite = unittest.defaultTestLoader.discover(str(root))
report = unittest.TextTestRunner(verbosity=2).run(suite)
assert report.testsRun >= 26 and not report.skipped and report.wasSuccessful()
print("Passed", report.testsRun, "offline tests")
"""


class TestMentionReview(unittest.TestCase):
    def test_transferred_rules_and_corpus_guards(self):
        allowed = {"PATH", "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "COMSPEC", "PATHEXT", "PROGRAMDATA",
                   "LOCALAPPDATA", "PROGRAMFILES", "PROGRAMFILES(X86)", "LANG", "LC_ALL"}
        with TemporaryDirectory(prefix="mention-tests-") as work:
            env = {k: v for k, v in os.environ.items() if k.upper() in allowed}
            env.update(HOME=work, TMPDIR=work, TEMP=work, TMP=work)
            command = [sys.executable, "-I", "-B", "-S", "-W", "error", "-X", "utf8",
                       "-c", RUN, str(STUDY)]
            result = subprocess.run(command, cwd=work, env=env, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
            output = result.stdout.decode("utf8", errors="replace")
            self.assertEqual(result.returncode, 0, output[-4000:])
            self.assertIn("offline tests", output)
            print(output.strip().splitlines()[-1])


if __name__ == "__main__":
    unittest.main()
