"""Apply explicitly staged night-module changes before acquisition."""
import os
from pathlib import Path
import sys
from apply_stage import apply_staged, atomic

def main():
    home = Path(os.environ["ALLSKY_HOME"])
    state = Path("/data/ha-allsky-runtime")
    if not (state/"modules-pending.json").exists() and not (state/"modules-transaction.json").exists():
        return
    sys.path.insert(0, str(home/"scripts/modules"))
    def cleanup(key):
        if key == "starcount":
            from allsky_starcount import starcount_cleanup
            starcount_cleanup()
        elif key == "clearsky":
            from allsky_clearsky import clearsky_cleanup
            clearsky_cleanup()
        else:
            raise ValueError("Unexpected cleanup module")
    try:
        result = apply_staged(state, home/"scripts/modules", cleanup)
    except ValueError:
        # Keep rejected requests for explicit operator cancellation. Existing flow
        # remains unchanged; do not silently apply a stale request.
        atomic(state/"modules-result.json", b'{"status":"rejected"}')
        print("Native module request rejected", flush=True)
        return
    atomic(state/"modules-result.json", ('{"status":"'+result+'"}').encode())
    print("Native module staging:", result, flush=True)

if __name__ == "__main__":
    main()
