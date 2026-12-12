import sys
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock
import supervisor

class SupervisorTests(unittest.TestCase):
    def test_hq_restart_replaces_stale_inventory_only_after_validated_detection(self):
        from hashlib import sha256
        target = {"type": "RPi", "model": "HQ", "number": 0}
        clean = ("camera\tRPi\t0\timx477\t0\tHQ\t3040\t4056\tASI_TRUE\tBAYER_RG"
                 "\t1 2 0\tASI_IMG_RGB24 ASI_IMG_END\t1.55\tASI_FALSE\t12\tASI_FALSE\tASI_FALSE\n")
        settings = {"latitude": "49N", "longitude": "14E", "cameratype": "RPi",
                    "cameramodel": "HQ", "cameranumber": 0, "lastchanged": "2026-01-03 04:05:06"}
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            config = root / "config"
            config.mkdir()
            path = config / "connected_cameras.txt"
            path.write_text("stale inventory")
            profile = config / "settings.json"
            profile.write_text(json.dumps(settings))
            (config / "options.json").write_text('[{"name":"dayexposure","usage":"capture"}]')
            with (patch.object(supervisor, "STATE", root), patch.object(supervisor, "RUN", root),
                  patch.dict(supervisor.ENV, {}), patch.object(supervisor, "refresh_variables"),
                  patch.object(supervisor, "configure_mqtt", return_value=False),
                  patch.object(supervisor, "disk_ok", return_value=True),
                  patch.object(supervisor, "run"), patch.object(supervisor, "publish"),
                  patch.object(supervisor, "spawn") as spawn,
                  patch.object(supervisor, "selected_inventory", side_effect=[
                      ("", []), (clean, [target])]) as probe):
                supervisor.prepare({"capture_enabled": True})
                spawn.assert_not_called()
                self.assertEqual(path.read_text(), "stale inventory")
                supervisor.prepare({"capture_enabled": True})
                self.assertEqual(probe.call_count, 2)
                self.assertEqual(spawn.call_args_list[0].args[0], "capture")
                self.assertEqual(path.read_text(), clean)
                self.assertEqual(supervisor.ENV["HA_ALLSKY_CSI_SHA256"], sha256(clean.encode()).hexdigest())
                self.assertEqual(json.loads(profile.read_text()), settings)

    def tearDown(self):
        supervisor.stopping=False
        supervisor.stop(list(supervisor.children))
    def test_one_step_capture_provisions_then_starts(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p/"config").mkdir()
            (p/"camera-preview").mkdir()
            inventory = "camera\tZWO\t0\tASI Test\t0\tASI Test\n"
            (p/"camera-preview/connected_cameras.txt").write_text(inventory)
            settings = {"latitude":"49", "longitude":"14", "cameratype":"ZWO",
                        "cameramodel":"ASI Test", "cameranumber":0}
            def activate(state, latitude, longitude):
                (state/"config/settings.json").write_text(json.dumps(settings))
            with patch.object(supervisor,"STATE",p), \
                    patch.object(supervisor,"publish") as publish, \
                    patch.object(supervisor,"configure_mqtt",return_value=False), \
                    patch.object(supervisor,"activate",side_effect=activate) as activated, \
                    patch.object(supervisor,"refresh_variables"), \
                    patch.object(supervisor,"run",return_value=inventory), \
                    patch.object(supervisor,"disk_ok",return_value=True), \
                    patch.object(supervisor,"spawn") as spawn:
                supervisor.prepare({"capture_enabled":True,"latitude":"49,0","longitude":"14"})
                activated.assert_called_once_with(p,"49,0","14")
                publish.assert_any_call(capture=True,capture_state="starting",periodic=True)
                self.assertEqual([x.args[0] for x in spawn.call_args_list],["capture","periodic"])
    def test_one_step_no_camera(self):
        with tempfile.TemporaryDirectory() as d, \
                patch.object(supervisor,"STATE",Path(d)), \
                patch.object(supervisor,"publish") as publish, \
                patch.object(supervisor,"configure_mqtt",return_value=False), \
                patch.object(supervisor,"run",return_value='{"status":"no_camera","capture":false}'), \
                patch.object(supervisor,"spawn") as spawn:
            supervisor.prepare({"capture_enabled":True,"latitude":"49","longitude":"14"})
            publish.assert_any_call(capture_state="no_camera")
            spawn.assert_not_called()
    def test_restarting_existing_camera_with_native_coordinates(self):
        inventory = "camera\tZWO\t0\tASI Test\t0\tASI Test\n"
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            config = root / "config"
            config.mkdir()
            settings = config / "settings.json"
            settings.write_text(json.dumps({
                "latitude": "49.5N", "longitude": "14.25W", "cameratype": "ZWO",
                "cameramodel": "ASI Test", "cameranumber": 0}))
            before = settings.read_bytes()
            with patch.object(supervisor, "STATE", root), patch.object(supervisor, "RUN", root), \
                    patch.object(supervisor, "configure_mqtt", return_value=False), \
                    patch.object(supervisor, "refresh_variables"), \
                    patch.object(supervisor, "disk_ok", return_value=True), \
                    patch.object(supervisor, "run", return_value=inventory), \
                    patch.object(supervisor, "publish") as publish, \
                    patch.object(supervisor, "spawn") as spawn:
                supervisor.prepare({"capture_enabled": True})
            self.assertEqual([call.args[0] for call in spawn.call_args_list], ["capture", "periodic"])
            publish.assert_any_call(capture=True, capture_state="starting", periodic=True)
            self.assertEqual(settings.read_bytes(), before)
    def test_one_step_invalid_location(self):
        with tempfile.TemporaryDirectory() as d, \
                patch.object(supervisor,"STATE",Path(d)), \
                patch.object(supervisor,"publish") as publish, \
                patch.object(supervisor,"configure_mqtt",return_value=False), \
                patch.object(supervisor,"run") as run, \
                patch.object(supervisor,"spawn") as spawn:
            supervisor.prepare({"capture_enabled":True,"latitude":"","longitude":"14"})
            publish.assert_any_call(capture=False,periodic=False,capture_state="setup_error")
            run.assert_not_called()
            spawn.assert_not_called()
    def test_bad_inventory_never_starts_capture(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p/"config").mkdir()
            (p/"config/settings.json").write_text(json.dumps({
                "latitude": "49", "longitude": "14", "cameratype": "ZWO",
                "cameramodel": "ASI Test", "cameranumber": 0}))
            with patch.object(supervisor, "STATE", p), \
                    patch.object(supervisor, "publish") as publish, \
                    patch.object(supervisor, "configure_mqtt", return_value=False), \
                    patch.object(supervisor, "refresh_variables"), \
                    patch.object(supervisor, "run", return_value="camera\tZWO\t1\tASI Test\t0\tASI Test\n"), \
                    patch.object(supervisor, "spawn") as spawn:
                supervisor.prepare({"capture_enabled": True})
                publish.assert_any_call(capture_state="camera_missing_or_changed")
                spawn.assert_not_called()
    def test_native_first_save_and_cleanup(self):
        inventory = "camera\tZWO\t0\tASI Test\t0\tASI Test\n"
        opts = {"latitude":"49,5","longitude":"14","selected_camera":
                {"type":"ZWO","model":"ASI Test","number":0}}
        for drop_stamp in (False, True):
            with self.subTest(drop_stamp=drop_stamp), tempfile.TemporaryDirectory() as d:
                p=Path(d); conf=p/"config";conf.mkdir()
                settings=conf/"settings.json"; specific=conf/"settings_ZWO_ASI_Test.json"
                def native(args, timeout=60):
                    if str(args[0]).endswith("zwo-inventory"): return inventory
                    if str(args[1]).endswith("makeChanges.sh"):
                        settings.write_text(json.dumps({"cameratype":"ZWO","cameramodel":"ASI Test","cameranumber":0}))
                        specific.hardlink_to(settings)
                        (conf/"cc.json").write_text(json.dumps({"cameraType":"ZWO","cameraModel":"ASI Test","cameraNumber":0,"controls":[{"argumentName":"gain"}]}))
                        (conf/"cc_ZWO_ASI_Test.json").hardlink_to(conf/"cc.json")
                        (conf/"options.json").write_text('[{"name":"gain"}]')
                        return ""
                    self.assertTrue(str(args[1]).endswith("updateJsonFile.sh"))
                    values=json.loads(settings.read_text())
                    for i in range(6,len(args),3):
                        key, label, value=args[i:i+3]
                        if key=="lastchanged" and drop_stamp: continue
                        values[key]={"true":True,"false":False}.get(value,value)
                    settings.write_text(json.dumps(values))
                    return ""
                with patch.object(supervisor,"STATE",p),patch.object(supervisor,"run",side_effect=native):
                    if drop_stamp:
                        with self.assertRaises(ValueError): supervisor.native_first_camera(opts,conf)
                        self.assertEqual(list(conf.iterdir()),[])
                    else:
                        supervisor.native_first_camera(opts,conf)
                        data=json.loads(settings.read_text())
                        self.assertEqual((data["latitude"], data["longitude"]), ("49.5N", "14.0E"))
                        self.assertRegex(data["lastchanged"],r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
                        self.assertTrue(settings.samefile(specific))
                        before=settings.read_bytes()
                        with self.assertRaises(ValueError): supervisor.native_first_camera(opts,conf)
                        self.assertEqual(settings.read_bytes(),before)
    def test_rpi_argument_injection_never_reaches_native_launch(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            config = root / "config"
            config.mkdir()
            path = config / "settings.json"
            path.write_text(json.dumps({
                "latitude": "49N", "longitude": "14E", "cameratype": "RPi",
                "cameramodel": "HQ", "cameranumber": 0, "extraargs": "",
                "daytuningfile": "example.json\nmaximages=1"}))
            (config / "options.json").write_text(json.dumps([
                {"name": "daytuningfile", "usage": "capture"}]))
            before = path.read_bytes()
            with patch.object(supervisor, "STATE", root), \
                    patch.object(supervisor, "configure_mqtt", return_value=False), \
                    patch.object(supervisor, "publish") as publish, \
                    patch.object(supervisor, "refresh_variables") as refresh, \
                    patch.object(supervisor, "selected_inventory") as inventory, \
                    patch.object(supervisor, "run") as native, \
                    patch.object(supervisor, "spawn") as spawn:
                supervisor.prepare({"capture_enabled": True})
                refresh.assert_not_called()
                inventory.assert_not_called()
                native.assert_not_called()
                spawn.assert_not_called()
                publish.assert_any_call(capture=False, periodic=False, capture_state="setup_error")
            self.assertEqual(path.read_bytes(), before)
    def test_capture_readiness_rejects_stale_log_and_error_frame(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); log=root/"capture.log"
            old=b"  > GOT IMAGE @ mean 0.516, gain 0.\n"
            log.write_bytes(old)
            capture=Mock();capture.poll.return_value=None
            periodic=Mock();periodic.poll.return_value=None
            with patch.object(supervisor,"CAPTURE_LOG",log),patch.object(supervisor,"RUN",root), \
                 patch.object(supervisor,"children",{"capture":capture,"periodic":periodic}), \
                 patch.object(supervisor,"capture_log_offset",len(old)), \
                 patch.object(supervisor,"state",{"capture_state":"starting"}), \
                 patch.object(supervisor,"publish") as publish,patch.object(supervisor,"stop") as stop:
                (root/"image.jpg").write_bytes(b"notification image")
                supervisor.capture_tick();publish.assert_not_called()
                with log.open("ab") as f: f.write(b"ERROR: camera failure\n")
                supervisor.capture_tick();publish.assert_not_called()
                with log.open("ab") as f: f.write(b"  > GOT IMAGE @ mean 0.5")
                supervisor.capture_tick();publish.assert_not_called()
                with log.open("ab") as f: f.write(b"16, (auto) gain 50.\n")
                supervisor.capture_tick()
                publish.assert_called_once_with(capture=True,capture_state="started",periodic=True)
                publish.reset_mock();capture.poll.return_value=1
                supervisor.capture_tick()
                stop.assert_called_once_with(["capture","periodic"])
                publish.assert_called_once_with(capture=False,periodic=False,capture_state="startup_failed",capture_exit=1)
    def test_group_stop(self):
        supervisor.spawn("test",[sys.executable,"-c","import time; time.sleep(60)"])
        p=supervisor.children["test"]
        supervisor.stop(["test"])
        self.assertIsNotNone(p.poll())
        self.assertNotIn("test",supervisor.children)
    def test_csi_readiness_requires_this_capture_generation(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            marker = root / "csi-frame.ready"
            capture = Mock(); capture.poll.return_value = None
            periodic = Mock(); periodic.poll.return_value = None
            token = "a" * 32
            with patch.object(supervisor, "RUN", root), \
                    patch.object(supervisor, "children", {"capture": capture, "periodic": periodic}), \
                    patch.object(supervisor, "state", {"capture_state": "starting", "camera_type": "RPi"}), \
                    patch.dict(supervisor.ENV, {"HA_ALLSKY_CAPTURE_ID": token}), \
                    patch.object(supervisor, "publish") as publish:
                (root / "image.jpg").write_bytes(b"notification is not an exposure")
                for value in (None, "", "b" * 32, "a" * 16):
                    if value is not None:
                        marker.write_text(value)
                    supervisor.capture_tick()
                    publish.assert_not_called()
                marker.write_text(token + "\n")
                supervisor.capture_tick()
                publish.assert_called_once_with(capture=True, capture_state="started", periodic=True)
                publish.reset_mock()
                marker.unlink()
                marker.symlink_to(root / "token")
                (root / "token").write_text(token)
                supervisor.capture_tick()
                publish.assert_not_called()
    def test_timeout(self):
        import subprocess
        with self.assertRaises(subprocess.TimeoutExpired):
            supervisor.run([sys.executable,"-c","import time; time.sleep(60)"],timeout=.1)
    def test_timeout_cleans_group_after_leader_exit(self):
        import os
        import signal
        import subprocess
        child_code = """import os, signal, sys, time
from pathlib import Path
pidfile, marker = map(Path, sys.argv[1:])
def stop(*_):
    marker.write_text("terminated")
    sys.exit(0)
signal.signal(signal.SIGTERM, stop)
pidfile.write_text(str(os.getpid()))
time.sleep(30)
"""
        parent_code = """import subprocess, sys
subprocess.Popen([sys.executable, "-c", sys.argv[1], *sys.argv[2:]])
"""
        with tempfile.TemporaryDirectory() as d:
            pidfile, marker = Path(d)/"pid", Path(d)/"marker"
            try:
                with self.assertRaises(subprocess.TimeoutExpired):
                    supervisor.run([sys.executable, "-c", parent_code,
                                    child_code, str(pidfile), str(marker)], timeout=2)
                self.assertEqual(marker.read_text(), "terminated")
            finally:
                # Do not leak a child into the runner if the regression recurs.
                if pidfile.exists() and not marker.exists():
                    try:
                        os.kill(int(pidfile.read_text()), signal.SIGKILL)
                    except ProcessLookupError:
                        pass
    def test_shutdown_interrupts_provision(self):
        supervisor.stopping=True
        with self.assertRaises(InterruptedError):
            supervisor.run([sys.executable,"-c","import time; time.sleep(60)"])
if __name__=="__main__": unittest.main()
