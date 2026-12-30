from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import policy_flow as f
import verify_transfer as v


class Archive(unittest.TestCase):
    def test_inventory(self):
        self.assertEqual(len(v.CASES),24)
        self.assertEqual(len(v.OUTCOMES),7)
        self.assertEqual(len(set(v.FIXED)),len(v.FIXED))
        self.assertEqual(sorted(p.relative_to(v.ROOT).as_posix() for p in (*f.OLD,*f.HEAD)),list(v.LINKED))
        self.assertEqual(f.BASE,v.CONTRACT)
        self.assertEqual(f.PROJECTION,v.PROJECTION)
        self.assertEqual(f.SUPPORT,v.SUBSET)
        self.assertEqual(f.PLACEMENT,v.IDENTITIES)

    def test_construction(self):
        calls=v.commands("a"*64,"b"*64,"c"*64,"d"*64)
        import contextlib,io
        with patch.object(v.subprocess,"run") as run,contextlib.redirect_stdout(io.StringIO()):
            with patch.dict(v.os.environ,{"TEST_PRIVATE_MARKER":"hidden"}):
                v.execute(calls)
        self.assertEqual(run.call_count,6)
        self.assertEqual([k.args[0][-1] for k in run.call_args_list],[(c*64) for c in "abbccc"])
        for j,p in enumerate(run.call_args_list):
            self.assertNotIn("TEST_PRIVATE_MARKER",p.kwargs["env"])
            self.assertEqual(p.kwargs["cwd"],v.HERE)
            self.assertEqual(p.args[0][-len(calls[j]):],calls[j])
            self.assertTrue(p.kwargs["check"])
        for invalid in ("example","g"*64,"a"*63,"A"*64):
            with self.assertRaises(ValueError):
                v.commands(invalid,"a"*64,"b"*64,"c"*64)

    def test_contract(self):
        with TemporaryDirectory() as root:
            home=Path(root).resolve()
            out=home/"release.lock"
            receipt={"transfer":"a"*64,"possibility":"b"*64,"verification":[],"files":{},"external":{}}
            with patch.object(v,"OUT",out),patch.object(v,"inventory",return_value=receipt),patch.object(v,"execute") as e:
                import io,contextlib
                with contextlib.redirect_stdout(io.StringIO()):
                    v.main(["--record",receipt["transfer"],receipt["possibility"]])
                    with self.assertRaises(ValueError):
                        v.main(["--record",receipt["transfer"],receipt["possibility"]])
                    pin=v.secure(out.read_bytes())
                    v.main(["--inventory",pin])
                    self.assertEqual(e.call_count,1)
                    v.main(["--check",pin])
                    self.assertEqual(e.call_count,2)
                    out.write_bytes(out.read_bytes()+b" ")
                    with self.assertRaises(ValueError):
                        v.main(["--check",pin])
                    self.assertEqual(e.call_count,2)

    def test_wrong_files(self):
        with TemporaryDirectory() as root:
            folder=Path(root).resolve()
            p=folder/"misc"
            p.write_bytes(b"{}\n")
            self.assertEqual(v.read(p),{})
            with self.assertRaises(ValueError):
                v.read(p,"f"*64)
            p.write_bytes(b"{ }\n")
            with self.assertRaises(ValueError):
                v.read(p)
            with patch.object(v,"ROOT",folder):
                (folder/"SIMULATION.txt").write_bytes(b"simulated\n")
                with self.assertRaises(ValueError):
                    v.inventory("0"*64,"0"*64)
