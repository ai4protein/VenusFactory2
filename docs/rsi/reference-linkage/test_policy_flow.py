import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import policy_flow as f
from test_method_order import offers,questions


class Flow(unittest.TestCase):
    def test_lazy_imports_under_guard(self):
        code="""import policy_flow as flow
import sys
sys.addaudithook(flow.guard([],[]))
np=flow.m.np
assert np.unique(np.array([1,0,1],dtype=np.int16)).tolist()==[0,1]
assert np.isin(np.array([1,3]),[2,3]).tolist()==[False,True]
"""
        opts=["-S"] if sys.flags.no_site else []
        subprocess.run([sys.executable,"-B",*opts,"-W","error","-c",code],cwd=f.HERE,check=True)

    def test_access(self):
        for stage in ("--plan","--choose","--repeat","--check"):
            read,write=f.permitted(stage)
            rule=f.guard(read,write)
            self.assertFalse(set(read)&set(write))
            self.assertEqual(len(read),len(set(read)))
            for x in read:
                rule("open",(x,"rb",os.O_RDONLY))
                with self.assertRaises(PermissionError):
                    rule("open",(x,"wb",os.O_WRONLY|os.O_CREAT|os.O_EXCL))
            for x in write:
                rule("open",(x,"xb",os.O_CREAT|os.O_WRONLY|os.O_EXCL))
                with self.assertRaises(PermissionError):
                    rule("open",(x,"wb",os.O_CREAT|os.O_WRONLY))
            for path in (f.HERE/"questions_endpoint.json",f.HERE/"endpoint.lock",f.PRIVATE/"tokens",
                         f.m.STUDY/"effects.lock",f.m.STUDY/"support.lock"):
                with self.assertRaises(PermissionError):
                    rule("open",(str(path),"rb",os.O_RDONLY))
            for event in ("socket.getaddrinfo","socket.connect","subprocess.Popen","os.system"):
                with self.assertRaises(PermissionError):
                    rule(event,())
        with self.assertRaises(ValueError):
            f.permitted("--score")

    def test_receipt(self):
        doc=dict(plan="a"*64,routes={f.route(g,b).name:"e"*64 for g in f.GROUPS for b in f.BLOCKS})
        record=f.receipt(doc,"c"*64)
        import project_panels as pp
        pp.verify_receipt(record,pp.sha(pp.read(pp.LOCK)) if pp.LOCK.exists() else f.PROJECTION,
                          f.SUPPORT,"c"*64)
        self.assertEqual(len(set(f.ROUTES)),24)
        with self.assertRaises(ValueError):
            f.route("invalid",2)
        with self.assertRaises(ValueError):
            f.route("classes",True)

    def test_structure(self):
        if not f.QUESTIONS.exists():
            self.skipTest("requires numerical support archive")
        data=f.structure()
        self.assertEqual([len(data[g]) for g in f.GROUPS],[10,8])

    def test_reference(self):
        if not f.FIT.exists():
            self.skipTest("requires immutable original fitting panel")
        ref,fit=f.fixed()
        self.assertEqual(len(ref.fixed),6)
        self.assertEqual(len(fit),12)

    def test_trace(self):
        fit=questions(3,2)
        ref=f.m.d.Reference(fit)
        rows=questions(5,2,7)
        drafts=offers()
        with TemporaryDirectory() as tmp,patch.object(f,"HERE",Path(tmp).resolve()):
            args=(drafts,ref,fit,rows,"classes","c"*64,(0,))
            current=f.walk(*args,"--choose")
            self.assertEqual(f.walk(*args,"--repeat"),current)
            with self.assertRaises(FileExistsError):
                f.walk(*args,"--choose")
            with self.assertRaises(ValueError):
                f.walk(*args[:-2],"d"*64,(0,),"--check")
