from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import first_camera_transaction as transaction
from camera_inventory import (
    discover, rpi_choices, rpi_listing_choices,
    clean_native_rpi_inventory, rpi_inventory,
)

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

    def test_real_haos_imx477_inventory_ignores_only_phantom_slots(self):
        # Actual HAOS Raspberry Pi 4 / IMX477 upstream metadata output.
        valid = ("camera\tRPi\t0\timx477\t0\tHQ\t3040\t4056"
                 "\tASI_TRUE\tBAYER_RG\t1 2 0\tASI_IMG_RGB24 ASI_IMG_END"
                 "\t1.55\tASI_FALSE\t12\tASI_FALSE\tASI_FALSE\n")
        blank = "\t" + "\t".join(["", "0", "", "0", "0", "", "", "", "", "0.00", "", "0", "", ""]) + "\n"
        phantoms = "".join("camera\tRPi\t" + str(i) + blank for i in range(1, 9))
        original = "# native headers\n" + valid + phantoms + "libcamera\tGain\t1\n"
        self.assertEqual(rpi_choices(original), [HQ])
        cleaned = clean_native_rpi_inventory(original)
        self.assertEqual(cleaned, "# native headers\n" + valid + "libcamera\tGain\t1\n")
        self.assertEqual(rpi_choices(cleaned), [HQ])
        # A real Pi 4 also emits the unconditional Flip control for EACH
        # empty camera. Do not attach those controls to the genuine HQ.
        flip = ("libcamera\tFlip\tFlip: 0->None 1->Horiz 2->Vert 3->Both"
                "\t3\t0\t0\tNOT_SET\tASI_FALSE\tASI_TRUE\tASI_FLIP\n")
        real = valid + flip + "libcamera\tSharpness\tSharpness\n"
        slots = "".join(row + flip for row in phantoms.splitlines(keepends=True))
        self.assertEqual(clean_native_rpi_inventory(real + slots), real)
        self.assertEqual(clean_native_rpi_inventory(real), real)
        # Do not silently erase another genuinely identified CSI camera.
        second = valid.replace("\t0\timx477\t", "\t1\timx219\t").replace("\tHQ\t", "\tV2\t")
        with self.assertRaisesRegex(ValueError, "Only one CSI camera"):
            rpi_choices(original + second)
        self.assertIn(second, clean_native_rpi_inventory(original + second))
        # A nonempty malformed slot must not be mistaken for an empty one.
        corrupt = "\t".join(["camera", "RPi", "1", "", "0", "", "0", "0",
                             "ASI_TRUE", "", "", "", "0.00", "", "0", "", ""]) + "\n"
        with self.assertRaisesRegex(ValueError, "incomplete"):
            rpi_choices(valid + corrupt)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            rpi_choices(valid + valid)

    def test_rpi_inventory_cleans_output_outside_pinned_upstream(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            home = root / "home"
            state = root / "data"
            home.mkdir()
            state.mkdir()
            for item in ("variables.sh", "scripts", "version", "config_repo", "bin"):
                (home / item).mkdir()
            (home / "config_repo" / "RPi_camera_info.txt.repo").write_text(
                "imx477\t0\tHQ\t1.55\t0\tASI_FALSE\n")
            real = ("camera\tRPi\t0\timx477\t0\tHQ\t3040\t4056"
                    "\tASI_TRUE\tBAYER_RG\t1 2 0\tASI_IMG_RGB24 ASI_IMG_END"
                    "\t1.55\tASI_FALSE\t12\tASI_FALSE\tASI_FALSE\n")
            phantom = "\t".join(["camera", "RPi", "1", "", "0", "", "0", "0", "", "", "", "", "0.00", "", "0", "", ""]) + "\n"
            native = real + phantom

            def generated(args, timeout):
                isolated = Path(next(a.split("=", 1)[1] for a in args
                                     if a.startswith("ALLSKY_HOME=")))
                (isolated / "config" / "connected_cameras.txt").write_text(native)
                return native

            with (patch("camera_inventory.rpi_discover", return_value=[HQ]),
                  patch("camera_inventory.shutil.which", return_value="/usr/bin/rpicam-still")):
                output = rpi_inventory(generated, home, state)
            self.assertEqual(output, real)
            self.assertEqual(list(state.iterdir()), [])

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
