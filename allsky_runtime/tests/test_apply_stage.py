import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from apply_stage import apply_staged
from module_flow import MODULES

class ApplyStageTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.state=Path(self.temp.name)
        self.flow=self.state/"config/modules/postprocessing_night.json"
        self.flow.parent.mkdir(parents=True)
        self.initial={k:{"module":"allsky_"+k+".py","enabled":True} for k in ("loadimage","overlay","saveimage")}
        self.flow.write_text(json.dumps(self.initial))
        self.meta={k:{"module":v[1][:-3],"events":["night"],"arguments":{}} for k,v in MODULES.items()}
        self.pending=self.state/"modules-pending.json"
        self.journal=self.state/"modules-transaction.json"
        self.cleaned=[]
        p=patch("stage_plan.native_metadata",side_effect=lambda root,key:self.meta[key])
        p.start();self.addCleanup(p.stop)
    def stage(self,edits):
        self.pending.write_text(json.dumps({"base":hashlib.sha256(self.flow.read_bytes()).hexdigest(),"edits":edits}))
    def apply(self,cleanup=None):
        return apply_staged(self.state,self.state,cleanup or self.cleaned.append)
    def test_enable_and_disable(self):
        raw=self.flow.read_bytes()
        self.stage({"starcount":{"enabled":True}})
        self.assertEqual(self.apply(),"applied")
        self.assertEqual((self.state/"modules-before-edit.json").read_bytes(),raw)
        self.assertTrue(json.loads(self.flow.read_text())["starcount"]["enabled"])
        self.assertFalse(self.pending.exists())
        self.stage({"starcount":{"enabled":False}})
        self.assertEqual(self.apply(),"applied")
        self.assertEqual(self.cleaned,["starcount"])
        self.assertFalse(json.loads(self.flow.read_text())["starcount"]["enabled"])
        self.assertEqual(self.apply(),"idle")
    def test_cleanup_interruption_retries(self):
        self.stage({"starcount":{"enabled":True}});self.apply()
        self.stage({"starcount":{"enabled":False}})
        before=self.flow.read_bytes()
        def fail(key):raise RuntimeError("interrupted")
        with self.assertRaises(RuntimeError):self.apply(fail)
        self.assertEqual(self.flow.read_bytes(),before)
        self.assertTrue(self.journal.exists())
        self.assertEqual(self.apply(),"applied")
        self.assertEqual(self.cleaned,["starcount"])
    def test_recovery_after_replace(self):
        self.stage({"clearsky":{"enabled":True}})
        before=hashlib.sha256(self.flow.read_bytes()).hexdigest()
        from stage_plan import prepare
        new,_=prepare(self.flow.read_bytes(),self.state,json.loads(self.pending.read_text()))
        self.journal.write_text(json.dumps({"before":before,"after":hashlib.sha256(new).hexdigest()}))
        self.flow.write_bytes(new)
        self.assertEqual(self.apply(),"applied")
        self.assertFalse(self.pending.exists())
        self.assertFalse(self.journal.exists())
    def test_stale_rejected(self):
        self.stage({"clearsky":{"enabled":True}})
        self.flow.write_text(self.flow.read_text()+" ")
        raw=self.flow.read_bytes()
        with self.assertRaises(ValueError):self.apply()
        self.assertEqual(self.flow.read_bytes(),raw)
        self.assertFalse(self.journal.exists())
