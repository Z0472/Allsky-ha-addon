"""Explicit, non-root first-camera configuration preview. Never starts capture."""
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from activation import single_camera_model

HOME = Path("/opt/runtime/allsky")
STATE = Path("/data/ha-allsky-runtime")
CONFIG = STATE / "config"
ENV = dict(os.environ, ALLSKY_HOME=str(HOME), HOME="/home/allsky")

def run(args, timeout=30):
    return subprocess.run(args, env=ENV, check=True, timeout=timeout,
                          text=True, capture_output=True).stdout

def main():
    if os.geteuid() == 0:
        raise RuntimeError("Run as the allsky user, not root")
    with (STATE / "provision.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        inventory = run([str(HOME / "bin/zwo-inventory")])
        lines = inventory.splitlines()
        if not lines:
            print(json.dumps({"status": "no_camera", "capture": False}))
            return
        model = single_camera_model(inventory)
        # Never replace any active configuration. Stage generated files for review.
        destination = STATE / "camera-preview"
        connected = CONFIG / "connected_cameras.txt"
        if destination.exists() or destination.is_symlink() or connected.exists() or connected.is_symlink():
            raise RuntimeError("Existing camera configuration or preview; refusing overwrite")
        stage = Path(tempfile.mkdtemp(prefix=".camera-", dir=STATE))
        created = False
        try:
            with connected.open("x") as f:
                created = True
                f.write(inventory)
            # Original Allsky capability-only mode opens the camera, reads capabilities and exits.
            run([str(HOME / "bin/capture_ZWO"), "-debuglevel", "3",
                 "-cameranumber", "0", "-cc_file", str(stage / "cc.json")], 60)
            cc = json.loads((stage / "cc.json").read_text())
            if (cc.get("cameraType") != "ZWO"
                    or cc.get("cameraModel") != model
                    or not isinstance(cc.get("controls"), list)
                    or not cc["controls"]):
                raise RuntimeError("Invalid upstream capabilities")
            run(["php", "/opt/upstream/scripts/createAllskyOptions.php",
                 "--cc-file", str(stage / "cc.json"),
                 "--options-file", str(stage / "options.json"),
                 "--settings-file", str(stage / "settings.json")], 60)
            for name in ("cc.json", "options.json", "settings.json"):
                json.loads((stage / name).read_text())
            (stage / "connected_cameras.txt").write_text(inventory)
            stage.rename(destination)
            print(json.dumps({"status": "preview_ready", "model": cc["cameraModel"], "capture": False}))
        finally:
            if created:
                connected.unlink(missing_ok=True)
            if stage.exists():
                shutil.rmtree(stage)

if __name__ == "__main__":
    main()
