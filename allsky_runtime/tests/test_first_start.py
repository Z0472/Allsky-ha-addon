import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock
from first_start import GuidedSetup

class FirstStartTests(unittest.TestCase):
    def test_explicit_consent_and_restart(self):
        with TemporaryDirectory() as d:
            root=Path(d); state=root/"data"; state.mkdir(); (state/"config").mkdir(); run=root/"run";run.mkdir()
            opts={"guided_setup":True,"capture_enabled":False}
            inventory=Mock(return_value="camera\tZWO\t0\tASI Test\t0\tASI Test\n")
            def prepare(o):
                (state/"config/settings.json").write_text("{}")
                (run/"status.json").write_text('{"capture":true,"capture_state":"starting"}')
            p=Mock(side_effect=prepare)
            g=GuidedSetup(state,run,opts,inventory,p,Mock(),lambda:False)
            self.assertTrue(g.start());g.detect();p.assert_not_called()
            self.assertEqual(json.loads(g.status.read_text())["state"],"ready")
            g.request.write_text(json.dumps({"latitude":"49,5","longitude":"14.2","camera":{"number":0,"type":"ZWO","model":"ASI Test"}}))
            g.tick();self.assertEqual(p.call_args.args[0]["latitude"],"49.5");self.assertEqual(p.call_args.args[0]["selected_camera"]["number"],0)
            self.assertTrue(g.consent.exists());self.assertEqual(json.loads(g.status.read_text())["state"],"starting")
            g.tick();self.assertEqual(json.loads(g.status.read_text())["state"],"starting")
            (run/"status.json").write_text('{"capture":false,"capture_state":"startup_failed"}')
            g.tick();self.assertEqual(json.loads(g.status.read_text())["state"],"configured_error")
            p.reset_mock();g=GuidedSetup(state,run,opts,inventory,p,Mock(),lambda:False)
            self.assertTrue(g.start());self.assertTrue(p.call_args.args[0]["capture_enabled"])
            self.assertEqual(json.loads(g.status.read_text())["state"],"starting")
            (run/"status.json").write_text('{"capture":true,"capture_state":"started"}')
            g.tick();self.assertEqual(json.loads(g.status.read_text())["state"],"started")
    def test_no_camera_no_capture(self):
        with TemporaryDirectory() as d:
            p=Mock();g=GuidedSetup(d,d,{"guided_setup":True},Mock(return_value=""),p,Mock(),lambda:False)
            self.assertTrue(g.start());g.detect();p.assert_not_called()
            self.assertEqual(json.loads(g.status.read_text())["state"],"no_camera")

    def test_multiple_camera_choices(self):
        from activation import camera_choices
        self.assertEqual(camera_choices("camera\tZWO\t0\tASI A\t0\tASI A\ncamera\tZWO\t1\tASI B\t0\tASI B\n")[1],{"number":1,"type":"ZWO","model":"ASI B"})
