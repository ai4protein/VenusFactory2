"""Exercise the archived command from a fresh interpreter, including its CLI parser."""
import subprocess
import sys
import unittest
from portable import ROOT
from test_gate import journal
from updates import support


class Archive(unittest.TestCase):
    def test_cli_replay(self):
        def invoke(key):
            return subprocess.run([sys.executable,"-B","-E","-S","-W","error","portable.py",key],
                                  cwd=ROOT,capture_output=True)
        self.assertNotEqual(invoke("0"*64).returncode,0)
        run=invoke("807d72607aec8daf5135bacd1a9e1235e81beea0e5a1948f89be4d64314cc22f")
        self.assertEqual(run.returncode,0,run.stderr)
        self.assertEqual(run.stdout.decode().splitlines()[-1],"780ab54b1f9a21e98c40b9c3e05ee216c5763931b1c0ac0bf43d5bd341c6813c")

    def test_support_units(self):
        self.assertEqual(support([journal((0,1,1)),journal((0,-1,0))]),
                         dict(journals=2,units=6,ties_by_window=[6,0,3]))
