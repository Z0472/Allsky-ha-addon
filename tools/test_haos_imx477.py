"""Offline checks for haos-imx477.sh. No host files, Docker or camera required."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).with_name("haos-imx477.sh")
BOARD = "Raspberry Pi 4 Model B Rev 1.1"
BASE = b"kernel=u-boot.bin\n# example\n[pi4]\ndtoverlay=vc4-kms-v3d\n[all]\n"
ADD = b"camera_auto_detect=0\ndtoverlay=imx477\n"
namespace = {"__name__": "boot_test"}
exec(SCRIPT.read_text().split("<<'PYTHON'\n", 1)[1].rsplit("\nPYTHON", 1)[0], namespace)


class BootSetup(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cfg = self.root / "config.txt"
        self.cfg.write_bytes(BASE)
        self.bak = self.root / "config.txt.backup-before-imx477"
        self.dtbo = self.root / "overlays/imx477.dtbo"
        self.dtbo.parent.mkdir()
        self.dtbo.touch()

    def invoke(self, mode, board=BOARD):
        with redirect_stdout(StringIO()), patch("os.sync"):
            namespace["main"](self.root, board, mode)

    def test_check_does_not_write(self):
        self.invoke("--check")
        self.assertEqual(self.cfg.read_bytes(), BASE)
        self.assertFalse(self.bak.exists())

    def test_round_trip(self):
        for _ in range(2):
            self.invoke("--apply")
            self.invoke("--apply")
            self.assertEqual(self.cfg.read_bytes(), BASE + ADD)
            self.assertEqual(self.bak.read_bytes(), BASE)
            self.invoke("--restore")
            self.assertEqual(self.cfg.read_bytes(), BASE)

    def test_line_endings_and_comments(self):
        old = BASE.replace(b"\n", b"\r\n") + b"#camera_auto_detect=1"
        self.cfg.write_bytes(old)
        self.invoke("--apply")
        self.assertEqual(self.cfg.read_bytes(), old+b"\r\n"+ADD.replace(b"\n", b"\r\n"))
        self.invoke("--restore")
        self.assertEqual(self.cfg.read_bytes(), old)

    def test_existing_disabled_detection(self):
        self.cfg.write_bytes(BASE + b"camera_auto_detect=0\n")
        self.invoke("--apply")
        self.assertEqual(self.cfg.read_bytes(), BASE + ADD)

    def test_partial_or_custom_config(self):
        for change in (b"camera_auto_detect=1", b"dtoverlay=imx219", b"include custom.txt",
                       b"[pi4]", b"start_x=1", ADD + ADD):
            with self.subTest(change=change):
                self.cfg.write_bytes(BASE + change)
                with self.assertRaises(SystemExit):
                    self.invoke("--apply")
                self.assertEqual(self.cfg.read_bytes(), BASE + change)
                self.assertFalse(self.bak.exists())

    def test_host_and_overlay_required(self):
        with self.assertRaises(SystemExit):
            self.invoke("--apply", "Raspberry Pi 5 Model B Rev 1.0")
        self.dtbo.unlink()
        with self.assertRaises(SystemExit):
            self.invoke("--apply")
        self.assertEqual(self.cfg.read_bytes(), BASE)
        self.assertFalse(self.bak.exists())

    def test_unrelated_backup(self):
        self.bak.write_bytes(b"earlier backup")
        with self.assertRaises(SystemExit):
            self.invoke("--apply")
        self.assertEqual(self.cfg.read_bytes(), BASE)
        self.assertEqual(self.bak.read_bytes(), b"earlier backup")

    def test_no_blind_restore(self):
        with self.assertRaises(SystemExit):
            self.invoke("--restore")
        self.invoke("--apply")
        changed = BASE + ADD + b"# new settings\n"
        self.cfg.write_bytes(changed)
        with self.assertRaises(SystemExit):
            self.invoke("--restore")
        self.assertEqual(self.cfg.read_bytes(), changed)

    def test_replace_failure(self):
        with patch("os.replace", side_effect=OSError("read only")), self.assertRaises(OSError):
            self.invoke("--apply")
        self.assertEqual(self.cfg.read_bytes(), BASE)
        self.assertEqual(self.bak.read_bytes(), BASE)
        self.assertFalse(list(self.root.glob("imx477-*")))

    def test_docker_wrapper(self):
        fake = self.root / "docker"
        fake.write_text("""#!/bin/sh
if [ "$3" = inspect ]; then echo sha256:local; exit 0; fi
printf '%s\n' "$@"
""")
        fake.chmod(0o700)
        for args in ([], ["--check"], ["--apply"], ["--restore"], ["--bad"], ["--apply", "other"]):
            result = subprocess.run(["/bin/sh", str(SCRIPT), *args], env={"PATH": str(self.root)},
                                    capture_output=True, text=True)
            with self.subTest(args=args):
                if args in (["--bad"], ["--apply", "other"]):
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(result.stdout, "")
                    continue
                self.assertEqual(result.returncode, 0, result.stderr)
                cmd = result.stdout.splitlines()
                self.assertEqual(cmd[-1], args[0] if args else "--check")
                for flag in ("--network=none", "--read-only", "--cap-drop=ALL", "--pull=never"):
                    self.assertIn(flag, cmd)
                self.assertEqual("type=bind,source=/mnt/boot,target=/bootcfg,readonly" in cmd,
                                 cmd[-1] == "--check")


if __name__ == "__main__":
    unittest.main()
