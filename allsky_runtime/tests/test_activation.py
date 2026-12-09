import json
from pathlib import Path
import tempfile
import unittest
from activation import (activate, coordinates, native_coordinates,
                        single_camera_model, validate_rpi_capture_settings)

class ActivationTests(unittest.TestCase):
    def fixture(self, path):
        p=Path(path); (p/"config").mkdir(); (p/"camera-preview").mkdir()
        f=p/"camera-preview"
        (f/"cc.json").write_text(json.dumps({"cameraType":"ZWO","cameraModel":"ASI Test","sensorWidth":100,"sensorHeight":100,"controls":[{}]}))
        (f/"settings.json").write_text(json.dumps({"cameratype":"ZWO","cameramodel":"ASI Test","cameranumber":0}))
        (f/"options.json").write_text(json.dumps([{"name":"gain"}]))
        (f/"connected_cameras.txt").write_text("camera\tZWO\t0\tASI Test\t0\tASI Test\n")
        return p
    def test_coordinates(self):
        self.assertEqual(coordinates(" 48,23658 ", "-14,25"), (48.23658, -14.25))
        self.assertEqual(coordinates("48.23658", "-14.25"), (48.23658, -14.25))
        for lat,lon in [("nan",0),(91,0),(0,181),("",0),("1,2.3",0),("90,1",0),(0,"-180,1")]:
            with self.assertRaises(ValueError): coordinates(lat,lon)
    def test_native_coordinate_formats(self):
        for latitude, longitude, expected in [
            ("49.123N", "16.25E", (49.123, 16.25)),
            (" 49,123s ", "16.25w", (-49.123, -16.25)),
            (".5s", "1.e", (-0.5, 1)),
            ("+90", "-180", (90, -180)),
            ("0S", "0W", (0, 0)),
        ]:
            with self.subTest(latitude=latitude, longitude=longitude):
                self.assertEqual(coordinates(latitude, longitude), expected)
        for lat, lon in [("49E", 0), (0, "16N"), ("-1S", 0), (0, "+1E"),
                         ("91N", 0), (0, "181W"), ("NS", 0), ("nanN", 0)]:
            with self.subTest(latitude=lat, longitude=lon), self.assertRaises(ValueError):
                coordinates(lat, lon)
        self.assertEqual(native_coordinates(-1.5, -14.125), ("1.5S", "14.125W"))
        self.assertEqual(native_coordinates(0, 0.0000001), ("0.0N", "0.0000001E"))
    def test_activation_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p=self.fixture(d); self.assertEqual(activate(p,49,14),"ASI Test")
            c=p/"config"; s=json.loads((c/"settings.json").read_text())
            self.assertEqual((s["latitude"],s["longitude"]),("49.0N","14.0E")); self.assertFalse(s["useremotewebsite"])
            self.assertEqual((c/"settings.json").stat().st_ino,(c/"settings_ZWO_ASI_Test.json").stat().st_ino)
            with self.assertRaises(FileExistsError): activate(p,50,15)
            self.assertEqual(json.loads((c/"settings.json").read_text())["latitude"],"49.0N")
    def test_inventory(self):
        valid = "camera\tZWO\t0\tASI Test\t0\tASI Test\n"
        self.assertEqual(single_camera_model(valid), "ASI Test")
        for value in ("", valid + valid, valid.replace("ZWO", "RPi"),
                      valid.replace("\t0\tASI", "\t1\tASI"),
                      valid.replace("Test\n", "Other\n"), "camera\tZWO\t0\tASI Test"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                single_camera_model(value)
    def test_refuse_inventory_capability_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            p=self.fixture(d)
            (p/"camera-preview/connected_cameras.txt").write_text("camera\tZWO\t0\tASI Other\t0\tASI Other\n")
            with self.assertRaises(ValueError): activate(p,49,14)
            self.assertFalse((p/"config/settings.json").exists())
    def test_refuse_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            p=self.fixture(d)
            (p/"camera-preview/settings.json").write_text('{"cameratype":"ZWO","cameramodel":"other","cameranumber":0}')
            with self.assertRaises(ValueError): activate(p,49,14)
            self.assertFalse((p/"config/settings.json").exists())

    def rpi_settings(self):
        # Relevant fields from pinned config_repo/options.json.repo. Selection
        # uses the same usage=capture property as native convertJSON.php.
        settings = {"cameratype": "RPi", "cameramodel": "HQ", "cameranumber": 0,
                    "filename": "image.jpg", "daytuningfile": "", "nighttuningfile": "",
                    "config": "[none]", "extraargs": "", "dayexposure": 100.0,
                    "focusmode": False, "timeformat": "%Y%m%d %H:%M:%S",
                    "latitude": "33.8S", "longitude": "70.5W", "locale": "C.UTF-8"}
        names = [name for name in settings if name != "cameratype"]
        options = [{"name": name, "usage": "capture"} for name in names]
        options.append({"name": "overlay_description", "usage": "overlay"})
        return settings, options

    def test_rpi_capture_defaults_and_spaced_paths(self):
        settings, options = self.rpi_settings()
        settings.update(daytuningfile="/usr/share/libcamera/ipa/rpi/vc4/imx477.json",
                        nighttuningfile="config/myFiles/HQ tuning café.json",
                        filename="sky image.jpg", overlay_description="first line\nsecond line")
        before = json.dumps(settings, sort_keys=True)
        self.assertIsNone(validate_rpi_capture_settings(settings, options))
        self.assertEqual(json.dumps(settings, sort_keys=True), before)
        settings["daytuningfile"] = None  # The native converter omits nulls.
        del settings["nighttuningfile"]
        validate_rpi_capture_settings(settings, options)

    def test_rpi_capture_rejects_an_extra_argument_line(self):
        settings, options = self.rpi_settings()
        for name in ("daytuningfile", "nighttuningfile", "filename", "timeformat", "config"):
            for separator in ("\n", "\r", "\r\n", "\0"):
                # Harmless maximages proves a second argument cannot enter
                # through a text field while the actual extraargs stays empty.
                changed = dict(settings, **{name: "value" + separator + "maximages=1"})
                with self.subTest(name=name, separator=repr(separator)), self.assertRaises(ValueError):
                    validate_rpi_capture_settings(changed, options)
        # A future capture text setting must receive the same boundary check.
        with self.assertRaises(ValueError):
            validate_rpi_capture_settings(dict(settings, futuretext="x\nmaximages=1"),
                                          options + [{"name": "futuretext", "usage": "capture"}])

    def test_rpi_capture_paths_preserve_native_shell_quotes(self):
        settings, options = self.rpi_settings()
        for name in ("filename", "daytuningfile", "nighttuningfile"):
            for value in ("O'Brien.json", "file\tname.json", "file\x1bname.json", 17):
                with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                    validate_rpi_capture_settings(dict(settings, **{name: value}), options)

    def test_rpi_capture_rejects_non_scalar_and_non_finite_values(self):
        settings, options = self.rpi_settings()
        for value in ([100], {"value": 100}, float("nan"), float("inf")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_rpi_capture_settings(dict(settings, dayexposure=value), options)
        with self.assertRaises(ValueError):
            validate_rpi_capture_settings(dict(settings, extraargs="--quality 90"), options)

    def test_rpi_capture_requires_native_option_metadata(self):
        settings, _ = self.rpi_settings()
        for options in (None, [], [{"name": "overlay_description", "usage": "overlay"}],
                        [None], [{"name": "filename\nmaximages", "usage": "capture"}]):
            with self.subTest(options=options), self.assertRaises(ValueError):
                validate_rpi_capture_settings(settings, options)
if __name__=="__main__": unittest.main()
