"""Synthetic camera configuration exclusively for the container restart CI gate."""
import json
import os
from pathlib import Path
import sys

# Direct script execution adds tests/, not its parent, to sys.path.
# Resolve the packaged runtime explicitly, even with Python isolated mode.
RUNTIME = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RUNTIME))
import overlay_selection as o
from settings_stage import paths

assert Path(o.__file__).resolve().parent == RUNTIME
if sys.argv[1:] == ["--check-imports"]:
    print("Packaged overlay selection imports verified")
    raise SystemExit(0)
if sys.argv[1:]:
    raise SystemExit("Unexpected fixture arguments")

state = Path("/data/ha-allsky-runtime")
config = state / "config"
trusted = Path("/opt/upstream/config_repo/overlay/config") / o.CORE
core = config / "overlay/config" / o.CORE
assert core.read_bytes() == trusted.read_bytes()
settings = {"cameratype":"ZWO", "cameramodel":"ASI CI fixture", "cameranumber":0,
            "daytimeoverlay":o.CORE, "nighttimeoverlay":o.CORE, "uselogin":True}
generic,specific = paths(config,settings)
with generic.open("x") as f:
    json.dump(settings,f)
os.link(generic,specific)
