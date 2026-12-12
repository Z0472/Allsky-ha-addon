import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from native_camera import JOURNAL, change_camera, choose_camera, recover, snapshot, profile_files, journal_profiles
from activation import camera_choices


def inventory(*models):
    return "".join(f"camera\tZWO\t{i}\t{name}\t0\t{name}\n" for i, name in enumerate(models))


class CameraChangeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = Path(tmp.name)
        self.config = self.state / "config"
        self.config.mkdir()
        self.old = {"cameratype": "ZWO", "cameramodel": "A", "cameranumber": 0,
                    "latitude": "49N", "longitude": "16E", "daytimeoverlay": "custom.json"}
        self.profile("A", self.old)
        self.old_options = '[{"name":"cameramodel"}]'
        (self.config / "options.json").write_text(self.old_options)
        self.inventory = inventory("A")
        (self.config / "connected_cameras.txt").write_text(self.inventory)
        self.stop, self.start, self.variables = Mock(), Mock(), Mock()

    def profile(self, model, settings):
        for stem, data in [("settings", settings), ("cc", {"cameraType": "ZWO", "cameraModel": model,
                                                           "cameraNumber": settings["cameranumber"]})]:
            generic = self.config / (stem + ".json")
            generic.unlink(missing_ok=True)
            specific = self.config / (stem + "_ZWO_" + model + ".json")
            specific.write_text(json.dumps(data))
            generic.hardlink_to(specific)

    def operation(self, model=None, number=None, run=None, restart=True):
        def native(args, timeout):
            if args[0].endswith('/zwo-inventory'):
                return self.inventory
            if args[0].endswith('/createAllskyOptions.php'):
                caps = json.loads(Path(args[args.index("--cc-file") + 1]).read_text())
                Path(args[args.index("--options-file") + 1]).write_text(json.dumps(caps["cameraModels"]))
                return ""
            self.assertIn("WebUI", args)
            selected = args[-1]
            index = int(args[args.index("cameranumber") + 3])
            self.profile(selected, dict(cameratype="ZWO", cameramodel=selected, cameranumber=index,
                                        latitude="49N", longitude="16E", daytimeoverlay="default"))
            return ""
        return change_camera(dict(model=model, number=number, restart=restart), self.state, Path("/native"),
                             run or native, True, self.stop, self.start, self.variables)

    def test_refresh_same_with_additional_camera_then_select(self):
        self.inventory = inventory("B", "A")
        self.operation()
        s = json.loads((self.config / "settings.json").read_text())
        self.assertEqual((s["cameramodel"], s["cameranumber"], s["daytimeoverlay"]), ("A", 1, "custom.json"))
        self.operation("B", restart=False)
        s = json.loads((self.config / "settings.json").read_text())
        self.assertEqual((s["cameramodel"], s["cameranumber"]), ("B", 0))
        self.assertTrue((self.config / "settings.json").samefile(self.config / "settings_ZWO_B.json"))
        self.start.assert_called_once()  # only the checked restart
        self.assertTrue(s["lastchanged"])

    def test_refresh_adopts_single_replacement(self):
        self.inventory = inventory("B")
        self.operation()
        self.assertEqual(json.loads((self.config / "settings.json").read_text())["cameramodel"], "B")
        self.assertEqual(json.loads((self.config / "settings_ZWO_A.json").read_text()), self.old)

    def test_multiple_replacements_refresh_lists_without_changing_active_profile(self):
        self.inventory = inventory("B", "C")
        self.assertIn("Select", self.operation())
        choices = json.loads((self.config / "options.json").read_text())
        self.assertEqual([o["value"] for o in choices], ["A", "B", "C"])
        self.assertEqual(json.loads((self.config / "settings.json").read_text()), self.old)
        self.stop.assert_not_called()
        self.start.assert_not_called()

    def test_no_devices_stale_selection_or_duplicate_never_stops_capture(self):
        for attached, model, number in [((), None, None), (("B",), "A", None),
                                        (("B","B"), "B", 1), (("B",), "B", 2)]:
            self.inventory = inventory(*attached)
            with self.subTest(attached=attached), self.assertRaises(ValueError):
                self.operation(model, number)
        self.stop.assert_not_called()
        self.assertEqual(json.loads((self.config / "settings.json").read_text()), self.old)
        self.assertFalse((self.state / JOURNAL).exists())

    def test_failed_native_rebuild_restores_data_hardlinks_inventory_and_resumes(self):
        def failing(args, timeout):
            if args[0].endswith('/zwo-inventory'):
                return inventory("A", "B")
            (self.config / "options.json").write_text("partial")
            self.profile("B", dict(cameratype="ZWO", cameramodel="B", cameranumber=1))
            raise RuntimeError("camera probe failed")
        with self.assertRaisesRegex(RuntimeError, "camera probe failed"):
            self.operation("B", run=failing)
        self.assertEqual((self.config / "options.json").read_text(), self.old_options)
        self.assertEqual((self.config / "connected_cameras.txt").read_text(), inventory("A"))
        self.assertEqual(json.loads((self.config / "settings.json").read_text()), self.old)
        for stem in ("settings", "cc"):
            self.assertTrue((self.config / (stem+".json")).samefile(self.config / (stem+"_ZWO_A.json")))
            self.assertFalse((self.config / (stem+"_ZWO_B.json")).exists())
        self.start.assert_called_once()
        self.assertFalse((self.state / JOURNAL).exists())

    def test_switch_existing_zwo_to_hq_using_native_profile_generator(self):
        from native_camera import switch_backend
        target = {"number": 0, "type": "RPi", "model": "HQ"}
        inventory = ("camera\tRPi\t0\timx477\t0\tHQ\t3040\t4056"
                     "\tASI_TRUE\tBAYER_RG\t1 2 0\tASI_IMG_RGB24 ASI_IMG_END"
                     "\t1.55\tASI_FALSE\t12\tASI_FALSE\tASI_FALSE\n")
        native_calls = []

        def native(args, timeout):
            native_calls.append((args, timeout))
            self.assertIn("makeChanges.sh", str(args[1]))
            self.assertIn("--cameraTypeOnly", args)
            self.assertIn("cameratype", args)
            self.assertEqual(args[args.index("--from") + 1], "install")
            self.assertEqual(args[args.index("cameramodel") + 3], "HQ")
            self.assertEqual(args[-2:], ["ZWO", "RPi"])
            # Simulate the original Allsky generator's model-specific hardlinks.
            new_settings = dict(self.old, cameratype="RPi", cameramodel="HQ",
                                cameranumber=0, dayexposure=1)
            new_settings.pop("lastchanged", None)
            new_caps = {"cameraType": "RPi", "cameraModel": "HQ", "cameraNumber": 0}
            for name, value in (("settings", new_settings), ("cc", new_caps)):
                generic = self.config / (name + ".json")
                generic.unlink()
                specific = self.config / (name + "_RPi_HQ.json")
                specific.write_text(json.dumps(value))
                generic.hardlink_to(specific)
            (self.config / "options.json").write_text(json.dumps(
                [{"name": "dayexposure", "usage": "capture"}]))
            # Original Allsky helper can regenerate empty 1..8 slots.
            phantom = "\t".join(["camera", "RPi", "1", "", "0", "", "0", "0", "", "", "", "", "0.00", "", "0", "", ""]) + "\n"
            (self.config / "connected_cameras.txt").write_text(inventory + phantom)
            return ""

        def verify_before_launch():
            saved = self.config / "settings.json"
            self.assertTrue(saved.samefile(self.config / "settings_RPi_HQ.json"))
            self.assertRegex(json.loads(saved.read_text()).get("lastchanged", ""),
                             r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$")

        self.start.side_effect = verify_before_launch
        with (patch("camera_inventory.selected_inventory", return_value=(inventory, [target])),
              patch("camera_inventory.rpi_discover", return_value=[target])):
            result = switch_backend({"backend": "RPi", "restart": True},
                                    self.state, Path("/native"), native, True,
                                    self.stop, self.start, self.variables)
        self.assertIn("RPi HQ", result)
        self.assertEqual(len(native_calls), 1)
        self.stop.assert_called_once()
        self.start.assert_called_once()
        self.variables.assert_called_once()
        self.assertTrue((self.config / "settings.json").samefile(
            self.config / "settings_RPi_HQ.json"))
        self.assertEqual(json.loads((self.config / "settings_ZWO_A.json").read_text()), self.old)
        self.assertFalse((self.state / JOURNAL).exists())
        self.assertEqual((self.config / "connected_cameras.txt").read_text(), inventory)

    def test_failed_backend_switch_preserves_original_zwo_and_resumes(self):
        from native_camera import switch_backend
        target = {"number": 0, "type": "RPi", "model": "HQ"}
        inventory = ("camera\tRPi\t0\timx477\t0\tHQ\t3040\t4056"
                     "\tASI_TRUE\tBAYER_RG\t1 2 0\tASI_IMG_RGB24 ASI_IMG_END"
                     "\t1.55\tASI_FALSE\t12\tASI_FALSE\tASI_FALSE\n")
        def failing(args, timeout):
            (self.config / "settings.json").unlink()
            (self.config / "settings_RPi_HQ.json").write_text("partial")
            (self.config / "options.json").write_text("corrupt")
            raise RuntimeError("native RPi provisioning failed")

        with (patch("camera_inventory.selected_inventory", return_value=(inventory, [target])),
              patch("camera_inventory.rpi_discover", return_value=[target])):
            with self.assertRaisesRegex(RuntimeError, "native RPi provisioning failed"):
                switch_backend({"backend": "RPi", "restart": True},
                               self.state, Path("/native"), failing, True,
                               self.stop, self.start, self.variables)
        self.assertEqual(json.loads((self.config / "settings.json").read_text()), self.old)
        self.assertEqual((self.config / "options.json").read_text(), self.old_options)
        self.assertTrue((self.config / "settings.json").samefile(
            self.config / "settings_ZWO_A.json"))
        self.assertFalse((self.config / "settings_RPi_HQ.json").exists())
        self.start.assert_called_once()
        self.assertFalse((self.state / JOURNAL).exists())

    def test_cross_backend_rollback_keeps_original_native_profile(self):
        self.assertEqual(profile_files("HQ", "RPi"),
                         {"settings_RPi_HQ.json", "cc_RPi_HQ.json"})
        snapshot(self.state, "A", "HQ", "ZWO", "RPi")
        self.assertEqual(journal_profiles(self.state / JOURNAL),
                         ("A", "HQ", "ZWO", "RPi"))
        (self.config / "settings.json").unlink()
        (self.config / "settings_RPi_HQ.json").write_text('{"cameratype":"RPi"}')
        (self.config / "cc_RPi_HQ.json").write_text('{"cameraType":"RPi"}')
        recover(self.state)
        self.assertEqual(json.loads((self.config / "settings.json").read_text()), self.old)
        self.assertTrue((self.config / "settings.json").samefile(
            self.config / "settings_ZWO_A.json"))
        self.assertFalse((self.config / "settings_RPi_HQ.json").exists())
        self.assertFalse((self.state / JOURNAL).exists())

    def test_recover_interrupted_rebuild(self):
        snapshot(self.state, "A", "B")
        (self.config / "settings_ZWO_A.json").write_text("invalid")
        (self.config / "cc.json").unlink()
        (self.config / "cc_ZWO_B.json").write_text("partial")
        recover(self.state)
        recover(self.state)
        self.assertEqual(json.loads((self.config / "settings.json").read_text()), self.old)
        self.assertTrue((self.config / "cc.json").samefile(self.config / "cc_ZWO_A.json"))
        self.assertFalse((self.config / "cc_ZWO_B.json").exists())

    def test_reject_unknown_data_or_paths(self):
        with self.assertRaises(ValueError):
            self.operation("../wrong")
        with self.assertRaises(ValueError):
            choose_camera(camera_choices(inventory("B","B")), "A", None, None)


if __name__ == '__main__':
    unittest.main()
