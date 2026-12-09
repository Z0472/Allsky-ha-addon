"""CI: core imports must work without GPIO/I2C board detection."""
import importlib.abc
import os
import grp
import pwd
import tempfile
import stat
from pathlib import Path
import sys

class BlockHardware(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname in {"board", "busio"}:
            raise NotImplementedError("CI: no GPIO/I2C board available")
        return None

sys.meta_path.insert(0, BlockHardware())
sys.path.insert(0, str(Path(os.environ["ALLSKY_HOME"]) / "scripts/modules"))
import allsky_shared
for name in ("allsky_loadimage", "allsky_saveimage", "allsky_overlay"):
    __import__(name)
assert "board" not in sys.modules and "busio" not in sys.modules
try:
    allsky_shared.create_device("unused", "unused", 1)
except RuntimeError as exc:
    assert "I2C hardware is unavailable" in str(exc), exc
else:
    raise AssertionError("Unexpected I2C access")
print("Core and default image modules import without optional GPIO/I2C; I2C fails explicitly")

# Exercise original file ownership helper and native save-image code, not just imports.
import cv2
import numpy as np
import allsky_saveimage
assert pwd.getpwuid(os.getuid()).pw_name == "allsky"
assert grp.getgrgid(os.getgid()).gr_name == "allsky"
assert os.environ["ALLSKY_WEBSERVER_GROUP"] == "allsky"
assert os.environ["ALLSKY_OWNER"] == "allsky"
with tempfile.TemporaryDirectory(dir=os.environ["ALLSKY_TMP"]) as directory:
    p = Path(directory) / "permissions.txt"
    assert allsky_shared.create_file_web_server_access(str(p))
    info = p.stat()
    assert info.st_uid == os.getuid() and info.st_gid == os.getgid()
    assert stat.S_IMODE(info.st_mode) == 0o770
    out = Path(directory) / "synthetic.png"
    allsky_shared.CURRENTIMAGEPATH = str(out)
    original = np.full((32, 48, 3), (10, 20, 30), dtype=np.uint8)
    allsky_shared.image = original
    result = allsky_saveimage.saveimage({}, "postcapture")
    assert "Saved" in result, result
    decoded = cv2.imread(str(out))
    assert decoded is not None and np.array_equal(decoded, original)
print("Native file permissions and lossless save-image test passed")
