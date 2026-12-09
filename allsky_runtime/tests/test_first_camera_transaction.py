from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import first_camera_transaction as transaction
from camera_inventory import discover, rpi_choices, rpi_listing_choices

HQ = {"type": "RPi", "model": "HQ", "number": 0}


class FreshCameraTransactionTests(unittest.TestCase):
    def test_interrupted_first_install_recovers_only_new_camera(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            conf = root / "config"
            conf.mkdir()
            (conf / "myFiles").mkdir()
            (conf / "myFiles/allsky.db").write_bytes(b"existing DB")
            (root / "images").mkdir()
            (root / "images/retained.jpg").write_bytes(b"archive")
            transaction.begin(root, HQ)
            (conf / "settings_RPi_HQ.json").write_text("{}")
            (conf / "settings.json").hardlink_to(conf / "settings_RPi_HQ.json")
            (conf / "connected_cameras.txt").write_text("partial")
            (root / "guided-capture.json").write_text("{}")
            self.assertTrue(transaction.recover_on_start(root))
            self.assertFalse((conf / "settings.json").exists())
            self.assertFalse((root / "guided-capture.json").exists())
            self.assertEqual((conf / "myFiles/allsky.db").read_bytes(), b"existing DB")
            self.assertEqual((root / "images/retained.jpg").read_bytes(), b"archive")
            self.assertFalse(transaction.recover_on_start(root))
            transaction.begin(root, HQ)
            self.assertTrue(transaction.rollback(root))

    def test_unrelated_profile_never_deleted(self):
        with TemporaryDirectory() as d:
            root = Path(d); conf = root / "config"; conf.mkdir()
            old = conf / "settings_ZWO_ASI_Test.json"
            old.write_text("original")
            with self.assertRaises(ValueError):
                transaction.begin(root, HQ)
            self.assertEqual(old.read_text(), "original")
            old.unlink()
            transaction.begin(root, HQ)
            old.write_text("unexpected")
            with self.assertRaises(ValueError):
                transaction.recover_on_start(root)
            self.assertEqual(old.read_text(), "unexpected")

    def test_hq_native_inventory_and_malformed_rows(self):
        inventory = "camera\tRPi\t0\timx477\t2\tHQ\t3040\t4056\tASI_TRUE\tBAYER_RG\t1 2 0\tASI_IMG_RGB24 ASI_IMG_END\t1.55\tASI_FALSE\t12\tASI_FALSE\tASI_FALSE\n"
        self.assertEqual(rpi_choices("# native header\n" + inventory + "libcamera\tGain\t1\n"), [HQ])
        self.assertEqual(rpi_choices(inventory.replace("imx477", "unknown")), [])
        self.assertEqual(rpi_choices(""), [])
        with self.assertRaises(ValueError):
            rpi_choices(inventory.replace("3040", "1"))
        with self.assertRaises(ValueError):
            rpi_choices(inventory + inventory)
        with self.assertRaises(ValueError):
            rpi_choices(inventory + inventory.replace("\t0\timx477", "\t1\timx477"))
        with self.assertRaises(ValueError):
            rpi_choices(inventory + inventory.replace("\t0\timx477", "\t1\timx219"))
        self.assertEqual(rpi_choices(inventory.replace("\t0\timx477", "\t1\timx477")), [])


class CameraDiscoveryTests(unittest.TestCase):
    listing = "Available cameras\n-----------------\n0 : imx477 [4056x3040 12-bit RGGB] (/base/soc/i2c0mux/i2c@1/imx477@1a)\n    Modes: 'SRGGB12_CSI2P' : 4056x3040\n"

    def test_waiting_discovery_never_invokes_an_exposure(self):
        with TemporaryDirectory() as d:
            home = Path(d)
            (home / "bin").mkdir()
            (home / "bin/capture_RPi").write_bytes(b"native-binary-placeholder")
            usb = {"type": "ZWO", "model": "ASI Test", "number": 0}

            def enumerate_only(args, timeout):
                if args == [str(home / "bin/zwo-inventory")]:
                    return "camera\tZWO\t0\tASI Test\t0\tASI Test\n"
                self.assertEqual(args, ["/bin/bash", "-c", 'exec "$1" --list-cameras --verbose 2>&1', "_", "/usr/bin/rpicam-still"])
                return self.listing

            run = Mock(side_effect=enumerate_only)
            with patch("camera_inventory.shutil.which", return_value="/usr/bin/rpicam-still"):
                for _ in range(2):
                    self.assertEqual(discover(run, home, home), [usb, HQ])
            self.assertEqual(run.call_count, 4)
            self.assertEqual(sorted(p.name for p in home.iterdir()), ["bin"])

    def test_rejects_multiple_csi_sensors_and_changed_index(self):
        self.assertEqual(rpi_listing_choices(self.listing), [HQ])
        self.assertEqual(rpi_listing_choices("No cameras available!\n"), [])
        self.assertEqual(rpi_listing_choices(self.listing.replace("0 :", "1 :")), [])
        self.assertEqual(rpi_listing_choices(self.listing.replace("imx477", "imx219")), [])
        self.assertEqual(rpi_listing_choices(self.listing.replace("4056x3040", "2028x1520")), [])
        for extra in (self.listing.replace("0 :", "1 :"),
                      self.listing.replace("0 :", "1 :").replace("imx477", "imx219")):
            with self.assertRaises(ValueError):
                rpi_listing_choices(self.listing + extra)
        with self.assertRaises(ValueError):
            rpi_listing_choices("0 : malformed camera output\n")
