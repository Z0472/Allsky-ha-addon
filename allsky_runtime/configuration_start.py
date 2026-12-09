"""Offline configuration dispatcher; called only by non-root bootstrap before services."""
from pathlib import Path
import os
import settings_stage
import overlay_selection

TRUSTED = Path("/opt/upstream/config_repo/overlay/config/overlay-ZWO.json")

def apply(state=settings_stage.STATE, trusted=TRUSTED):
    state = Path(state)
    settings_stage.apply(state)
    # No overlay marker is normal, including on an unconfigured clean install.
    if not any(settings_stage.present(state / name) for name in settings_stage.OVERLAY_MARKERS):
        return "idle"
    return overlay_selection.apply_pending(state, trusted)

if __name__ == "__main__":
    if os.geteuid() == 0:
        raise SystemExit("Offline configuration must run as non-root")
    print("Offline overlay selection: " + apply(), flush=True)
