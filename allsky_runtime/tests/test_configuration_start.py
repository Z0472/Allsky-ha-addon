import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import configuration_start as c
import overlay_selection as o
import settings_stage as s

class ConfigurationStart(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = Path(tmp.name)
        self.config = self.state / "config"
        self.core = self.config / "overlay/config" / o.CORE
        self.user = self.config / "overlay/myTemplates" / o.USER
        self.core.parent.mkdir(parents=True)
        self.user.parent.mkdir()
        self.trusted = self.state / "trusted.json"
        for p in (self.core, self.user, self.trusted):
            p.write_bytes(b'{"fixture":true}')
            p.chmod(0o600)
        self.old = {"cameratype":"ZWO", "cameramodel":"ASI Test", "cameranumber":0,
                    "daytimeoverlay":o.CORE, "nighttimeoverlay":o.CORE}
        self.generic, self.specific = s.paths(self.config,self.old)
        self.generic.write_text(json.dumps(self.old))
        os.link(self.generic,self.specific)

    def stage(self):
        p = self.state / o.PENDING
        p.write_text(json.dumps({"base":s.digest(self.generic.read_bytes()),
                                 "template":s.digest(self.core.read_bytes()),
                                 "slots":["nighttimeoverlay"],"target":o.USER}))
        p.chmod(0o600)
        return p

    def test_idle_without_camera_configuration(self):
        self.generic.unlink()
        self.specific.unlink()
        self.assertEqual(c.apply(self.state,self.trusted),"idle")

    def test_staged_selection_and_restart(self):
        self.stage()
        self.assertEqual(c.apply(self.state,self.trusted),"applied")
        self.assertEqual(s.load(self.generic),dict(self.old,nighttimeoverlay=o.USER))
        self.assertTrue(self.generic.samefile(self.specific))
        self.assertEqual(c.apply(self.state,self.trusted),"idle")

    def test_conflict_blocks_start_and_preserves_pending(self):
        pending = self.stage()
        raw = pending.read_bytes()
        acquisition = self.state / "settings-pending.json"
        acquisition.write_text("{}")
        with self.assertRaises(RuntimeError):
            c.apply(self.state,self.trusted)
        self.assertEqual(pending.read_bytes(),raw)
        self.assertEqual(acquisition.read_text(),"{}")
        self.assertEqual(s.load(self.generic),self.old)

    def test_restart_recovers_interrupted_link(self):
        self.stage()
        with patch.object(o,"publish_link",side_effect=RuntimeError("crash")):
            with self.assertRaises(RuntimeError):
                c.apply(self.state,self.trusted)
        self.assertEqual(c.apply(self.state,self.trusted),"applied")
        self.assertTrue(self.generic.samefile(self.specific))

    def test_orphan_marker_blocks_start(self):
        (self.config / o.TEMP_LINK).symlink_to(self.state / "missing")
        with self.assertRaises(ValueError):
            c.apply(self.state,self.trusted)
        self.assertEqual(s.load(self.generic),self.old)
