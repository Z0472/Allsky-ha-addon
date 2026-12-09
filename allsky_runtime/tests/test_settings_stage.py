import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import settings_stage as s

class SettingsStage(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
    self.state=Path(self.tmp.name);self.config=self.state/"config";self.config.mkdir()
    self.old={"cameratype":"ZWO","cameramodel":"ASI Test","dayexposure":500,"dayautoexposure":True,"daymaxautoexposure":60000,"focusmode":False,"uselogin":True}
    self.options=[{"name":"dayexposure","type":"float","minimum":.064,"maximum":2000000},{"name":"focusmode","type":"boolean"},{"name":"dayautoexposure","type":"boolean"}]
    self.generic,self.specific=s.paths(self.config,self.old)
    self.generic.write_text(json.dumps(self.old));os.link(self.generic,self.specific)
    (self.config/"options.json").write_text(json.dumps(self.options))
 def stage(self,changes,base=None):
    (self.state/"settings-pending.json").write_text(json.dumps({"base":base or s.digest(self.generic.read_bytes()),"changes":changes}))
 def test_apply_preserves_hardlink_and_other_settings(self):
    self.stage({"dayexposure":100,"focusmode":True});s.apply(self.state)
    self.assertTrue(self.generic.samefile(self.specific))
    self.assertEqual(s.load(self.generic)["dayexposure"],100)
    self.assertTrue(s.load(self.generic)["uselogin"])
    self.assertTrue(s.load(self.generic)["focusmode"])
    self.assertEqual(s.load(self.state/"settings-before-edit.json"),self.old)
 def test_invalid_or_stale_rejected(self):
    for changes,base in [({"uselogin":False},None),({"dayexposure":-1},None),({"focusmode":"true"},None),({"dayexposure":100},"bad")]:
      self.stage(changes,base);s.apply(self.state)
      self.assertEqual(s.load(self.generic),self.old)
      self.assertEqual(s.load(self.state/"settings-result.json")["status"],"rejected")
 def test_recover_after_specific_replacement(self):
    self.stage({"focusmode":True})
    with patch.object(s,"restore_link",side_effect=RuntimeError("simulated crash")):
      with self.assertRaises(RuntimeError):s.apply(self.state)
    self.assertFalse(self.generic.samefile(self.specific))
    s.apply(self.state)
    self.assertTrue(self.generic.samefile(self.specific))
    self.assertTrue(s.load(self.generic)["focusmode"])
    self.assertFalse((self.state/"settings-pending.json").exists())

 def test_overlay_conflicts_preserve_native_and_pending_bytes(self):
    for name in s.OVERLAY_MARKERS:
      with self.subTest(marker=name):
        marker=self.state/name
        self.stage({"focusmode":True})
        pending=self.state/"settings-pending.json"
        before=pending.read_bytes()
        marker.symlink_to(self.state/"absent")
        with self.assertRaisesRegex(RuntimeError,"Conflicting acquisition and overlay"):
          s.apply(self.state)
        self.assertEqual(pending.read_bytes(),before)
        self.assertEqual(s.load(self.generic),self.old)
        self.assertTrue(self.generic.samefile(self.specific))
        self.assertTrue(marker.is_symlink())
        self.assertFalse((self.state/"settings-result.json").exists())
        pending.unlink();marker.unlink()
 def test_overlay_only_is_not_consumed_by_acquisition(self):
    marker=self.state/"overlay-selection-pending.json";marker.write_text("fixture")
    s.apply(self.state)
    self.assertEqual(marker.read_text(),"fixture")
    self.assertEqual(s.load(self.generic),self.old)
 def test_conflict_during_acquisition_recovery_preserves_journal(self):
    self.stage({"focusmode":True})
    with patch.object(s,"restore_link",side_effect=RuntimeError("simulated crash")):
      with self.assertRaises(RuntimeError):s.apply(self.state)
    journal=self.state/"settings-transaction.json";before=journal.read_bytes()
    marker=self.state/"overlay-selection-receipt.json";marker.write_text("fixture")
    with self.assertRaisesRegex(RuntimeError,"Conflicting acquisition and overlay"):
      s.apply(self.state)
    self.assertEqual(journal.read_bytes(),before)
    self.assertFalse(self.generic.samefile(self.specific))
    marker.unlink();s.apply(self.state)
    self.assertTrue(self.generic.samefile(self.specific))
    self.assertTrue(s.load(self.generic)["focusmode"])
